"""All HTTP routes. Logic lives in the other modules."""
import hashlib
import json
import secrets
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import inspect, select, text as sql_text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import db as cfg
import dialog
import money
import questions
import speech
import templates
import understand
from db import Base, engine, get_db
from models import Expense, HelperLink, Person, Settlement, User

Base.metadata.create_all(engine)  # ponytail: no migrations tool; add Alembic once real data must survive a schema change
if "item" not in {c["name"] for c in inspect(engine).get_columns("settlements")}:  # databases made before settlements had a reason
    with engine.begin() as conn:
        conn.execute(sql_text("ALTER TABLE settlements ADD COLUMN item VARCHAR(60) NULL"))
app = FastAPI(title="Voice money tracker")
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

Lang = Literal["en-IN", "hi-IN", "te-IN", "ta-IN", "ml-IN", "kn-IN"]
Category = Literal["food", "travel", "bills", "health", "shopping", "other"]
Amount = Annotated[Decimal, Field(gt=0, le=Decimal("100000000"), decimal_places=2)]
Text60 = Annotated[str | None, Field(default=None, max_length=60)]


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def local_naive(dt: datetime | None) -> datetime:
    """Store every time as naive local time; convert aware times (e.g. from JS toISOString) first."""
    if dt is None:
        return datetime.now().replace(microsecond=0)
    try:
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
    except (OverflowError, OSError, ValueError):  # e.g. year 9999 at -12:00, or pre-1970 on Windows
        raise HTTPException(422, "Date out of range")
    if not 2000 <= dt.year <= 2100:  # MySQL DATETIME can't hold year 1; nothing real is outside this
        raise HTTPException(422, "Date out of range")
    return dt.replace(microsecond=0)


def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    token = authorization.removeprefix("Bearer ").strip()
    user = db.scalar(select(User).where(User.token_hash == hash_token(token))) if token else None
    if user is None:
        raise HTTPException(401, "Unknown guest token")
    return user


class GuestIn(BaseModel):
    language: Lang = "en-IN"


@app.get("/api/health")
def health():
    return {"ok": True, "stub": cfg.STUB_AI}


@app.post("/api/guest")
@limiter.limit(cfg.RATE_LIMIT)  # no login needed, so cap how fast anyone can create accounts
def guest(request: Request, body: GuestIn, db: Session = Depends(get_db)):
    token = secrets.token_urlsafe(32)
    db.add(User(token_hash=hash_token(token), language=body.language))
    db.commit()
    return {"token": token}


def settings_out(u: User) -> dict:
    return {"name": u.name, "language": u.language, "speech_rate": u.speech_rate,
            "text_size": u.text_size, "reminder_day": u.reminder_day}


@app.get("/api/settings")
def get_settings(user: User = Depends(current_user)):
    return settings_out(user)


class SettingsIn(BaseModel):
    name: str | None = Field(None, max_length=50)
    language: Lang | None = None
    speech_rate: float | None = Field(None, ge=0.5, le=2.0)
    text_size: Literal["large", "extra-large"] | None = None
    reminder_day: int | None = Field(None, ge=1, le=28)


@app.put("/api/settings")
def put_settings(body: SettingsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for key, value in body.model_dump(exclude_unset=True).items():
        if value is None and key in ("language", "speech_rate", "text_size"):
            continue  # these columns can't be empty
        setattr(user, key, value)
    db.commit()
    return settings_out(user)


class ExpenseIn(BaseModel):
    client_id: str | None = Field(None, min_length=1, max_length=36)
    amount: Amount
    category: Category = "other"
    item: Text60 = None
    shop: Text60 = None
    person_id: int | None = None
    person_name: str | None = Field(None, max_length=50)
    paid_by: Literal["me", "them"] = "me"
    split: Literal["none", "equal", "full"] | None = None  # omitted + person -> equal
    spent_at: datetime | None = None
    lat: float | None = None
    lng: float | None = None
    spoken_text: str | None = Field(None, max_length=500)
    input_method: Literal["voice", "touch"] = "touch"


class SettlementIn(BaseModel):
    client_id: str | None = Field(None, min_length=1, max_length=36)
    amount: Amount
    person_id: int | None = None
    person_name: str | None = Field(None, max_length=50)
    direction: Literal["they_paid_me", "i_paid_them"]
    item: str | None = Field(None, max_length=60)
    settled_at: datetime | None = None
    spoken_text: str | None = Field(None, max_length=500)
    input_method: Literal["voice", "touch"] = "touch"


class PersonIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


def resolve_person(db: Session, user: User, person_id: int | None, person_name: str | None) -> Person | None:
    if person_id is not None:
        p = db.get(Person, person_id)
        if p is None or p.user_id != user.id:
            raise HTTPException(404, "Person not found")
        return p
    if person_name and person_name.strip():
        name = person_name.strip()
        p = db.scalar(select(Person).where(Person.user_id == user.id, Person.name == name))
        if p is None:
            p = Person(user_id=user.id, name=name)
            db.add(p)
            db.flush()
        return p
    return None


def owned(db: Session, model, row_id: int, user: User):
    row = db.get(model, row_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Not found")
    return row


@app.post("/api/expenses", status_code=201)
def add_expense(body: ExpenseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.client_id:
        existing = db.scalar(select(Expense).where(Expense.user_id == user.id, Expense.client_id == body.client_id))
        if existing is not None:
            person = db.get(Person, existing.person_id) if existing.person_id else None
            return questions.expense_dict(existing, person.name if person else None)
    person = resolve_person(db, user, body.person_id, body.person_name)
    split = (body.split or "equal") if person else "none"
    paid_by = body.paid_by if person else "me"
    amount = body.amount.quantize(money.CENT)
    e = Expense(user_id=user.id, client_id=body.client_id, amount=amount, my_share=money.my_share(amount, person is not None, paid_by, split),
                category=body.category, item=body.item, shop=body.shop,
                person_id=person.id if person else None, paid_by=paid_by, split=split,
                spent_at=local_naive(body.spent_at), lat=body.lat, lng=body.lng,
                spoken_text=body.spoken_text, input_method=body.input_method)
    db.add(e)
    try:
        db.commit()
    except IntegrityError:  # a twin request with the same client_id won the race: return its row
        db.rollback()
        if body.client_id and db.scalar(select(Expense.id).where(Expense.user_id == user.id, Expense.client_id == body.client_id)):
            return add_expense(body, user, db)
        raise
    return questions.expense_dict(e, person.name if person else None)


@app.delete("/api/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Expense, expense_id, user))
    db.commit()


@app.post("/api/settlements", status_code=201)
def add_settlement(body: SettlementIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.client_id:
        existing = db.scalar(select(Settlement).where(Settlement.user_id == user.id, Settlement.client_id == body.client_id))
        if existing is not None:
            person = db.get(Person, existing.person_id)
            return questions.settlement_dict(existing, person.name)
    person = resolve_person(db, user, body.person_id, body.person_name)
    if person is None:
        raise HTTPException(422, "A settlement needs a person")
    s = Settlement(user_id=user.id, client_id=body.client_id, person_id=person.id, amount=body.amount.quantize(money.CENT),
                   direction=body.direction, item=(body.item or '').strip() or None, settled_at=local_naive(body.settled_at),
                   spoken_text=body.spoken_text, input_method=body.input_method)
    db.add(s)
    try:
        db.commit()
    except IntegrityError:  # a twin request with the same client_id won the race: return its row
        db.rollback()
        if body.client_id and db.scalar(select(Settlement.id).where(Settlement.user_id == user.id, Settlement.client_id == body.client_id)):
            return add_settlement(body, user, db)
        raise
    return questions.settlement_dict(s, person.name)


@app.delete("/api/settlements/{settlement_id}", status_code=204)
def delete_settlement(settlement_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Settlement, settlement_id, user))
    db.commit()


@app.get("/api/history")
def get_history(date_from: date | None = None, date_to: date | None = None, person_id: int | None = None,
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    return questions.history(db, user.id, date_from, date_to, person_id=person_id)


def people_out(rows: list[dict]) -> list[dict]:
    return [{**r, "balance": str(r["balance"])} for r in rows]


@app.get("/api/people")
def get_people(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return people_out(questions.balances(db, user.id))


@app.post("/api/people", status_code=201)
def add_person(body: PersonIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = Person(user_id=user.id, name=body.name.strip())
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That person is already saved")
    return {"id": p.id, "name": p.name, "balance": "0.00"}


def reminder_text(db: Session, user: User, today: date) -> str | None:
    """Port of SplitSync reminders.js: on/after the chosen day, once a month, only if money is owed."""
    if not user.reminder_day or today.day < user.reminder_day:
        return None
    if user.reminder_last_shown and user.reminder_last_shown >= today.replace(day=1):
        return None
    owed = [b for b in questions.balances(db, user.id) if b["balance"] < 0]
    if not owed:
        return None
    user.reminder_last_shown = today
    return templates.reminder(today, owed, user.language)


@app.get("/api/home")
def home(user: User = Depends(current_user), db: Session = Depends(get_db)):
    today = date.today()
    total = questions.spend_total(db, user.id, questions.month_start(today), today)
    reminder = reminder_text(db, user, today)
    db.commit()
    return {"sentence": templates.month_sentence(total, user.language), "month_total": str(total),
            "recent": questions.history(db, user.id, limit=3), "reminder": reminder}


def person_names(db: Session, uid: int) -> list[str]:
    return list(db.scalars(select(Person.name).where(Person.user_id == uid)))


def turn(user: User, next_: str, text: str = "", **extra) -> dict:
    audio, mime = speech.speak(text, user.language, user.speech_rate)
    base = {"transcript": None, "intent": None, "draft": None, "expect": "anything",
            "choices": [], "missing": [], "big_check_text": None}
    return {**base, **extra, "next": next_, "reply_text": text, "reply_audio": audio, "reply_mime": mime}


def draft_turn(user: User, d: dict, people: list[str], **extra) -> dict:
    c = dialog.complete(d, people)
    d, lang = c["draft"], user.language
    if c["choices"]:
        a, b = c["choices"]
        return turn(user, "choose_person", templates.t("which_person", lang, a=a, b=b),
                    draft=d, expect="person", choices=c["choices"], **extra)
    if c["missing"]:
        field = c["missing"][0]
        return turn(user, "ask", templates.ask_text(field, lang), draft=d, expect=field, missing=c["missing"], **extra)
    big = templates.big_check_text(d, lang) if Decimal(d["amount"]) > 10000 else None
    return turn(user, "confirm", templates.confirm_text(d, lang), draft=d, expect="yes_no", big_check_text=big, **extra)


@app.post("/api/voice")
@limiter.limit(cfg.RATE_LIMIT)
def voice(request: Request, audio: UploadFile = File(...), draft: str = Form("{}"), expect: str = Form("anything"),
          user: User = Depends(current_user), db: Session = Depends(get_db)):
    """One spoken turn. Never saves: the phone saves after "yes" with POST /api/expenses or /api/settlements."""
    lang = user.language
    data = audio.file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "Recording too long")
    try:
        d = json.loads(draft or "{}")
    except json.JSONDecodeError:
        d = {}
    d = d if isinstance(d, dict) else {}
    transcript = speech.transcribe(data, audio.content_type or "audio/webm", lang)
    if not transcript:
        return turn(user, "retry", templates.t("not_heard", lang), draft=d, expect=expect)
    people = person_names(db, user.id)
    today = date.today()
    said = {"transcript": transcript}

    if expect in ("yes_no", "big_yes_no"):
        yn = dialog.quick_yes_no(transcript)
        p = None if yn else understand.parse(transcript, people, today, expect, d)
        intent = {"yes": "confirm_yes", "no": "confirm_no"}.get(yn) or p.intent
        if intent in ("add_expense", "add_settlement") and d.get("kind"):  # "no, it was 500": fix the draft, read it back again
            d = dialog.merge(d, p)
            d["spoken_text"] = f"{d.get('spoken_text') or ''} {transcript}".strip()[-500:]
            return draft_turn(user, d, people, intent=intent, **said)
        if intent == "confirm_yes":
            return turn(user, "save", draft=d, intent=intent, **said)
        if intent == "confirm_no":
            return turn(user, "form", draft=d, intent=intent, **said)
        if intent in ("undo", "repeat"):
            return turn(user, intent, draft=d, expect=expect, intent=intent, **said)
        return turn(user, "retry", templates.t("not_understood", lang), draft=d, expect=expect, intent=intent, **said)

    p = understand.parse(transcript, people, today, expect, d)
    said["intent"] = p.intent
    if p.intent in ("undo", "repeat"):
        return turn(user, p.intent, draft=d, expect=expect, **said)
    keep = {"draft": d, "expect": expect}  # a question mid-entry must not lose the half-finished entry
    if p.intent == "help":
        return turn(user, "answer", templates.t("help", lang), **keep, **said)
    if p.intent.startswith("ask_"):
        facts = questions.answer(db, user.id, p, today)
        return turn(user, "answer", understand.write_answer(transcript, facts, lang), **keep, **said)
    continuing = expect != "anything" and bool(d.get("kind"))
    if p.intent in ("add_expense", "add_settlement"):
        kind = d["kind"] if continuing else ("expense" if p.intent == "add_expense" else "settlement")
        d = dialog.merge(d if continuing else {}, p, kind)
    elif continuing and dialog.has_field(p, expect):
        d = dialog.merge(d, p)
    else:
        return turn(user, "retry", templates.t("not_understood", lang), draft=d, expect=expect, **said)
    d["spoken_text"] = f"{d.get('spoken_text') or ''} {transcript}".strip()[-500:]
    return draft_turn(user, d, people, **said)


class DraftIn(BaseModel):
    draft: dict


@app.post("/api/draft")
@limiter.limit(cfg.RATE_LIMIT)
def draft_step(request: Request, body: DraftIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return draft_turn(user, body.draft, person_names(db, user.id))


@app.post("/api/transcribe")
@limiter.limit(cfg.RATE_LIMIT)
def transcribe(request: Request, audio: UploadFile = File(...), user: User = Depends(current_user)):
    """Just the words, e.g. a name spoken on the People screen."""
    data = audio.file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "Recording too long")
    return {"text": speech.transcribe(data, audio.content_type or "audio/webm", user.language)}


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language: Lang


@app.post("/api/tts")
@limiter.limit(cfg.RATE_LIMIT)
def tts(request: Request, body: TtsIn, user: User = Depends(current_user)):
    audio, mime = speech.speak(body.text, body.language, user.speech_rate)
    return {"audio": audio, "mime": mime}


def revoke_links(db: Session, uid: int) -> None:
    db.execute(update(HelperLink).where(HelperLink.user_id == uid).values(revoked=True))


@app.get("/api/helper-link")
def get_helper_link(user: User = Depends(current_user), db: Session = Depends(get_db)):
    link = db.scalar(select(HelperLink).where(HelperLink.user_id == user.id, HelperLink.revoked.is_(False)))
    return {"token": link.token if link else None}


@app.post("/api/helper-link")
def create_helper_link(user: User = Depends(current_user), db: Session = Depends(get_db)):
    revoke_links(db, user.id)
    link = HelperLink(token=secrets.token_urlsafe(32), user_id=user.id)
    db.add(link)
    db.commit()
    return {"token": link.token}


@app.delete("/api/helper-link", status_code=204)
def delete_helper_link(user: User = Depends(current_user), db: Session = Depends(get_db)):
    revoke_links(db, user.id)
    db.commit()


@app.get("/api/shared/{token}")
def shared(token: str, db: Session = Depends(get_db)):
    """Read-only view for a trusted family member. No login; the long random token is the key."""
    link = db.get(HelperLink, token)
    if link is None or link.revoked:
        raise HTTPException(404, "This link is not working")
    owner = db.get(User, link.user_id)
    today = date.today()
    total = questions.spend_total(db, owner.id, questions.month_start(today), today)
    return {"name": owner.name, "language": owner.language,
            "sentence": templates.month_sentence(total, owner.language),
            "people": people_out(questions.balances(db, owner.id)),
            "history": questions.history(db, owner.id, limit=50)}


# The built frontend (frontend/dist), when present, is served by this same app: one address, so no CORS.
# Locally you can still use `npm run dev`; on the server (cPanel) this is what shows the page.
DIST = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()
if (DIST / "index.html").is_file():
    if (DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found")
        file = (DIST / path).resolve()
        if path and file.is_file() and file.is_relative_to(DIST):
            return FileResponse(file)
        return FileResponse(DIST / "index.html")  # app pages such as /shared/<token>
