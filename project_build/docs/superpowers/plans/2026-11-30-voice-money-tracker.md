# Voice-first Money Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the voice-first money tracker described in `gameplan.md` and the design spec: a React phone-style web app plus a FastAPI + MySQL backend. People record spending and ask questions by talking, with touch as a backup.

**Architecture:** The backend is a small set of focused Python modules:
- `money.py`: pure maths and name matching
- `questions.py`: fixed SQL and pandas
- `templates.py`: sentences in 5 languages
- `dialog.py`: voice turn logic
- `speech.py` and `understand.py`: Sarvam, Google and Claude, each with a stand-in mode
- `main.py`: routes only

The phone keeps the half-finished voice entry (the "draft") and the server is stateless. The React app has no router and no state library. Vite proxies `/api` to the backend.

**Tech Stack:**
- Backend: Python 3.14, FastAPI, SQLAlchemy 2, PyMySQL, MySQL 8, pandas, slowapi, httpx, anthropic SDK, pytest
- Frontend: Node 24, React, Vite, plain CSS

**Spec:** `project_build/docs/superpowers/specs/2026-11-30-voice-money-tracker-design.md`. Repo-root `gameplan.md` covers everything the spec doesn't.

## Global Constraints

- All files live under `C:\Users\GaMeZ\Testing_Grounds\wispr_hackathon\project_build\`. **Never run `git add`, `git commit` or `git push`.** The user commits later. Each task's "checkpoint" step replaces the usual commit step.
- Secrets live only in `project_build/.env`, which is listed in `project_build/.gitignore`. Never print or log key values.
- Categories are exactly `food, travel, bills, health, shopping, other`.
- Languages are exactly `en-IN, hi-IN, te-IN, ta-IN, ml-IN`.
- Money is `DECIMAL(12,2)` in MySQL and `Decimal` in Python. Never use float for stored money.
- Every query filters by the current user. Any id from a request that belongs to another user returns 404.
- One `db.commit()` per request, inside the route. `get_db` rolls back on error. Helpers never commit.
- Claude never calculates and never writes SQL. Every number comes from `questions.py`.
- The app only records money. No payment links, UPI or "pay now".
- Spoken text says "1,200 rupees" (or the word for rupees in that language), never "₹".
- UI rules:
  - body text at least 20px, buttons at least 56px tall, high contrast
  - icons always paired with words
  - amounts shown as ₹ with Indian grouping (₹1,00,000)
  - dialogs close only with a Cancel button
  - respect `prefers-reduced-motion`
  - spoken replies also shown on screen in an `aria-live` region
- Claude model `claude-opus-5-5`, effort `low`, server-side fallbacks `"default"` with beta `server-side-fallback-2026-07-01`.
- Sarvam:
  - STT: `POST https://api.sarvam.ai/speech-to-text` (multipart: `file`, `model=saaras:v4`, `mode=codemix`, `language_code`), header `api-subscription-key`, response `transcript`.
  - TTS: `POST https://api.sarvam.ai/text-to-speech` (JSON: `text`, `language_code`, `model=bulbul:v3`, `speaker`, `pace`), response `audios[]` of base64 WAV, text at most 2,500 characters.
- Times are stored as naive local datetimes (the laptop's clock). A timezone-aware value from the client is converted to local time first.

## File map

```
project_build/
  .gitignore                     Task 1
  .env.example                   Task 1  (real .env made by hand in Task 1, never committed)
  backend/
    requirements.txt             Task 1
    db.py                        Task 1  config from .env, engine, get_db
    models.py                    Task 1  5 tables
    main.py                      Task 1, grows in Tasks 3, 5, 6, 7  (routes only)
    money.py                     Task 2  my_share, balance, similarity, match_name
    questions.py                 Task 3, grows in Task 5  history/balances dicts, sums, forecast, answer facts
    templates.py                 Task 4  format_inr, sentences in 5 languages
    understand.py                Task 4 (stub + Parsed), Task 6 (real Claude calls)
    dialog.py                    Task 4  yes/no words, merge, complete
    speech.py                    Task 6  Sarvam -> Google -> None, stub
    seed.py                      Task 8
    tests/conftest.py            Task 1
    tests/test_basics.py         Task 1
    tests/test_money.py          Task 2
    tests/old_balance_check.mjs  Task 2  runs the OLD JS formula for comparison
    tests/test_entries.py        Task 3
    tests/test_dialog.py         Task 4
    tests/test_questions.py      Task 5
    tests/test_voice.py          Task 6
    tests/test_family.py         Task 7
  frontend/
    package.json, vite.config.js, index.html                                  Task 9 (vite.config.js again in Task 13)
    src/api.js, text.js, format.js, check.js, Entry.jsx, styles.css           Task 9
    src/main.jsx, App.jsx, TouchForm.jsx, recorder.js, VoiceFlow.jsx          Task 10
    src/screens/FirstLaunch.jsx, Home.jsx, History.jsx, People.jsx,
                Settings.jsx, FamilyView.jsx                                  Task 10
```

Task order:
- Tasks 1–8: backend, all with automated tests
- Tasks 9–10: frontend
- Task 11: end-to-end check in stub mode
- Task 12: real API keys
- Task 13: phone over a tunnel

Commands below are PowerShell. `$PB` means `C:\Users\GaMeZ\Testing_Grounds\wispr_hackathon\project_build`. Run `$PB = "C:\Users\GaMeZ\Testing_Grounds\wispr_hackathon\project_build"` once per shell.

---

### Task 1: Backend skeleton, config, tables, guest login, health

**Files:**
- Create: `project_build/.gitignore`, `project_build/.env.example`, `project_build/.env` (by hand, never committed)
- Create: `project_build/backend/requirements.txt`, `db.py`, `models.py`, `main.py`
- Test: `project_build/backend/tests/conftest.py`, `tests/test_basics.py`

**Interfaces:**
- Produces:
  - `db.get_db()`, a session dependency: rolls back on error and always closes. Routes call `db.commit()` themselves.
  - `db.SessionLocal`, `db.Base`, `db.engine`
  - config constants `db.STUB_AI: bool`, `db.SARVAM_API_KEY: str`, `db.GOOGLE_API_KEY: str`, `db.RATE_LIMIT: str`
  - `models.User`, `Person`, `Expense`, `Settlement`, `HelperLink`
  - `main.app`, `main.hash_token(token: str) -> str`, `main.current_user` (dependency returning `User`; 401 if the token is bad), `main.local_naive(dt: datetime | None) -> datetime`
  - routes: `GET /api/health -> {"ok": true, "stub": bool}`, `POST /api/guest {language?} -> {"token": str}`
  - test fixtures `client`, `make_guest(language="en-IN")` (returns a `TestClient` with an auth header and a `.token` attribute), `guest`

- [ ] **Step 1: Create the MySQL databases and user**

Generate a password (`python -c "import secrets; print(secrets.token_urlsafe(18))"`). Then ask the user to run the following in a MySQL root shell; suggest they type `! mysql -u root -p` in the prompt. Replace `PASSWORD`:

```sql
CREATE DATABASE IF NOT EXISTS voice_money CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS voice_money_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS 'voice'@'localhost' IDENTIFIED BY 'PASSWORD';
GRANT ALL PRIVILEGES ON voice_money.* TO 'voice'@'localhost';
GRANT ALL PRIVILEGES ON voice_money_test.* TO 'voice'@'localhost';
FLUSH PRIVILEGES;
```

- [ ] **Step 2: Write `.gitignore`, `.env.example` and `.env`**

`project_build/.gitignore`:
```
.env
.venv/
__pycache__/
.pytest_cache/
node_modules/
dist/
```

`project_build/.env.example`:
```
# Copy to .env and fill in. .env is never committed.
DATABASE_URL=mysql+pymysql://voice:PASSWORD@localhost:3306/voice_money?charset=utf8mb4
TEST_DATABASE_URL=mysql+pymysql://voice:PASSWORD@localhost:3306/voice_money_test?charset=utf8mb4
# 1 = fake speech and Claude (no keys needed). 0 = real services.
STUB_AI=1
SARVAM_API_KEY=
ANTHROPIC_API_KEY=
# Optional: only used as the fallback when Sarvam fails.
GOOGLE_API_KEY=
RATE_LIMIT=30/minute
```

`project_build/.env` is the same as `.env.example`, with the real password from Step 1 in both URLs.

- [ ] **Step 3: Create the virtual environment and install packages**

`project_build/backend/requirements.txt`:
```
fastapi
uvicorn[standard]
sqlalchemy>=2.0
pymysql
cryptography
python-dotenv
python-multipart
httpx
anthropic
pandas
slowapi
pytest
```

Run:
```powershell
cd $PB\backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
Expected: ends with `Successfully installed ...`, no errors.

- [ ] **Step 4: Write `db.py`**

```python
"""Settings from project_build/.env, the database engine, and the per-request session."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _require(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"Missing setting {name} in project_build/.env")
    return value


DATABASE_URL = _require("DATABASE_URL")
STUB_AI = os.environ.get("STUB_AI") == "1"
SARVAM_API_KEY = os.environ.get("SARVAM_API_KEY", "")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")  # optional fallback
RATE_LIMIT = os.environ.get("RATE_LIMIT", "30/minute")
if not STUB_AI:
    _require("SARVAM_API_KEY")
    _require("ANTHROPIC_API_KEY")  # read by the anthropic SDK itself

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
```

- [ ] **Step 5: Write `models.py`**

```python
"""The five tables from gameplan 6.1 (plus expenses.item, the thing bought)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from db import Base

MONEY = Numeric(12, 2)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str | None] = mapped_column(String(50))
    language: Mapped[str] = mapped_column(String(5), default="en-IN")
    speech_rate: Mapped[float] = mapped_column(Float, default=0.85)
    text_size: Mapped[str] = mapped_column(String(12), default="large")
    reminder_day: Mapped[int | None] = mapped_column(Integer)
    reminder_last_shown: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Person(Base):
    __tablename__ = "people"
    __table_args__ = (UniqueConstraint("user_id", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    my_share: Mapped[Decimal] = mapped_column(MONEY)
    category: Mapped[str] = mapped_column(String(10))
    item: Mapped[str | None] = mapped_column(String(60))
    shop: Mapped[str | None] = mapped_column(String(60))
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))
    paid_by: Mapped[str] = mapped_column(String(4), default="me")
    split: Mapped[str] = mapped_column(String(5), default="none")
    spent_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    spoken_text: Mapped[str | None] = mapped_column(String(500))
    input_method: Mapped[str] = mapped_column(String(5), default="touch")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Settlement(Base):
    __tablename__ = "settlements"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    direction: Mapped[str] = mapped_column(String(12))
    settled_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    spoken_text: Mapped[str | None] = mapped_column(String(500))
    input_method: Mapped[str] = mapped_column(String(5), default="touch")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class HelperLink(Base):
    __tablename__ = "helper_links"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

- [ ] **Step 6: Write the test fixtures and the failing tests**

`project_build/backend/tests/conftest.py`:
```python
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
load_dotenv(BACKEND.parent / ".env")
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["STUB_AI"] = "1"
os.environ["RATE_LIMIT"] = "1000/minute"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import models  # noqa: E402,F401
from db import Base, engine  # noqa: E402

Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)

import main  # noqa: E402


@pytest.fixture
def client():
    return TestClient(main.app)


@pytest.fixture
def make_guest():
    def make(language="en-IN"):
        c = TestClient(main.app)
        token = c.post("/api/guest", json={"language": language}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.token = token
        return c
    return make


@pytest.fixture
def guest(make_guest):
    return make_guest()
```

`project_build/backend/tests/test_basics.py`:
```python
def test_health_reports_stub_mode(client):
    assert client.get("/api/health").json() == {"ok": True, "stub": True}


def test_guest_gets_a_long_token(client):
    token = client.post("/api/guest", json={}).json()["token"]
    assert len(token) >= 40


def test_bad_token_is_rejected(client):
    r = client.get("/api/settings", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_guest_language_is_saved(make_guest):
    g = make_guest("hi-IN")
    assert g.get("/api/settings").json()["language"] == "hi-IN"
```

- [ ] **Step 7: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: errors with `ModuleNotFoundError: No module named 'main'`.

- [ ] **Step 8: Write `main.py`**

```python
"""All HTTP routes. Logic lives in the other modules."""
import hashlib
import secrets
from datetime import datetime
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.orm import Session

import db as cfg
from db import Base, engine, get_db
from models import User

Base.metadata.create_all(engine)  # ponytail: no migrations tool; add Alembic once real data must survive a schema change
app = FastAPI(title="Voice money tracker")
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

Lang = Literal["en-IN", "hi-IN", "te-IN", "ta-IN", "ml-IN"]


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def local_naive(dt: datetime | None) -> datetime:
    """Store every time as naive local time; convert aware times (e.g. from JS toISOString) first."""
    if dt is None:
        return datetime.now().replace(microsecond=0)
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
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
def guest(body: GuestIn, db: Session = Depends(get_db)):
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
```

- [ ] **Step 9: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `4 passed`.

- [ ] **Step 10: Checkpoint (no commit)**

Run `.venv\Scripts\python -m uvicorn main:app --port 8000`, open `http://127.0.0.1:8000/api/health`, and confirm it shows `{"ok":true,"stub":true}`. Then stop the server.

---

### Task 2: Money logic (`money.py`)

**Files:**
- Create: `project_build/backend/money.py`
- Test: `project_build/backend/tests/test_money.py`, `tests/old_balance_check.mjs`

**Interfaces:**
- Produces:
  - `money.CENT = Decimal("0.01")`
  - `money.my_share(amount: Decimal, has_person: bool, paid_by: str, split: str) -> Decimal`
  - `money.balance(expenses: Iterable[tuple[Decimal, Decimal, str]], settlements: Iterable[tuple[Decimal, str]]) -> Decimal`. Expenses are `(amount, my_share, paid_by)`, settlements are `(amount, direction)`. Positive means they owe you.
  - `money.similarity(a: str, b: str) -> float`
  - `money.match_name(spoken: str, names: list[str]) -> tuple[str, str | list[str]]`, which returns one of `("match", name)`, `("ambiguous", [name1, name2])` or `("new", spoken)`.

- [ ] **Step 1: Write the failing tests**

`project_build/backend/tests/test_money.py`:
```python
from decimal import Decimal as D

import money


def test_my_share_four_cases():
    assert money.my_share(D("500.00"), False, "me", "none") == D("500.00")
    assert money.my_share(D("500.00"), True, "me", "equal") == D("250.00")
    assert money.my_share(D("500.00"), True, "me", "full") == D("0.00")
    assert money.my_share(D("500.00"), True, "them", "full") == D("500.00")
    assert money.my_share(D("500.01"), True, "me", "equal") == D("250.01")


# Same cases as tests/old_balance_check.mjs, which runs the OLD SplitSync formula.
# Old JS shape: theirShare = amount - my_share, yourShare = my_share; 'you' = 'me'; 'they_paid_you' = 'they_paid_me'.
CASES = [
    ([(D("500"), D("250"), "me")], [], D("250")),
    ([(D("900"), D("450"), "them")], [], D("-450")),
    ([(D("1200"), D("0"), "me")], [(D("1200"), "they_paid_me")], D("0")),
    ([(D("500"), D("250"), "me"), (D("300"), D("300"), "them")], [(D("100"), "i_paid_them")], D("50")),
]


def test_balance_matches_old_splitsync_formula():
    for expenses, settlements, expected in CASES:
        assert money.balance(expenses, settlements) == expected


def test_similarity():
    assert money.similarity("Ravi", "ravi") == 1.0
    assert money.similarity("Ravi ji", "Ravi") == 0.85
    assert 0.5 < money.similarity("Ravee", "Ravi") < 0.6


def test_match_name():
    names = ["Ravi", "Ravindra", "Meena"]
    assert money.match_name("Ravi", names) == ("match", "Ravi")
    assert money.match_name("Ravi ji", names) == ("match", "Ravi")
    assert money.match_name("Ravee", names) == ("match", "Ravi")
    assert money.match_name("Ravin", names) == ("ambiguous", ["Ravi", "Ravindra"])
    assert money.match_name("Arjun", names) == ("new", "Arjun")
    assert money.match_name("Arjun", []) == ("new", "Arjun")
```

`project_build/backend/tests/old_balance_check.mjs` (copied verbatim from the old `js/store.js` `calcDirectBalanceFromData`):
```js
// Runs the OLD SplitSync balance formula on the same cases as test_money.py.
function calcDirectBalanceFromData(data, personId) {
  let net = 0;
  for (const e of data.directExpenses.filter(ex => ex.personId === personId)) {
    if (e.paidBy === 'you') {
      net += e.theirShare;
    } else {
      net -= e.yourShare;
    }
  }
  for (const s of data.directSettlements.filter(sx => sx.personId === personId)) {
    if (s.direction === 'they_paid_you') {
      net -= s.amount;
    } else {
      net += s.amount;
    }
  }
  return net;
}
const exp = (amount, myShare, paidBy) => ({ personId: 1, paidBy: paidBy === 'me' ? 'you' : 'them', theirShare: amount - myShare, yourShare: myShare });
const set = (amount, direction) => ({ personId: 1, amount, direction: direction === 'they_paid_me' ? 'they_paid_you' : 'you_paid_them' });
const cases = [
  [[exp(500, 250, 'me')], []],
  [[exp(900, 450, 'them')], []],
  [[exp(1200, 0, 'me')], [set(1200, 'they_paid_me')]],
  [[exp(500, 250, 'me'), exp(300, 300, 'them')], [set(100, 'i_paid_them')]],
];
console.log(JSON.stringify(cases.map(([e, s]) => calcDirectBalanceFromData({ directExpenses: e, directSettlements: s }, 1))));
```

- [ ] **Step 2: Check the old formula's output**

Run: `node $PB\backend\tests\old_balance_check.mjs`
Expected: `[250,-450,0,50]`. These match the `expected` column of `CASES`. If they don't match, stop and report.

- [ ] **Step 3: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest tests/test_money.py -q`
Expected: `ModuleNotFoundError: No module named 'money'`.

- [ ] **Step 4: Write `money.py`**

```python
"""Pure money maths and name matching. No database, no web code."""
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

CENT = Decimal("0.01")


def my_share(amount: Decimal, has_person: bool, paid_by: str, split: str) -> Decimal:
    """The user's own part of an expense, so spending questions are just SUM(my_share)."""
    if not has_person or split == "none":
        return amount
    if split == "equal":
        return (amount / 2).quantize(CENT, ROUND_HALF_UP)
    # split == "full": the person who did NOT pay owes all of it
    return Decimal("0.00") if paid_by == "me" else amount


def balance(expenses: Iterable[tuple[Decimal, Decimal, str]],
            settlements: Iterable[tuple[Decimal, str]]) -> Decimal:
    """Port of SplitSync calcDirectBalance. Positive = they owe you, negative = you owe them."""
    net = Decimal("0")
    for amount, share, paid_by in expenses:
        net += (amount - share) if paid_by == "me" else -share
    for amount, direction in settlements:
        net += -amount if direction == "they_paid_me" else amount
    return net


def similarity(a: str, b: str) -> float:
    """Port of SplitSync stringSimilarity (Dice coefficient on letter pairs)."""
    s1, s2 = (a or "").lower().strip(), (b or "").lower().strip()
    if s1 == s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    if s1 in s2 or s2 in s1:
        return 0.85
    b1 = {s1[i:i + 2] for i in range(len(s1) - 1)}
    b2 = {s2[i:i + 2] for i in range(len(s2) - 1)}
    return 2.0 * len(b1 & b2) / (len(b1) + len(b2))


def match_name(spoken: str, names: list[str], threshold: float = 0.5):
    """("match", name) | ("ambiguous", [a, b]) | ("new", spoken)."""
    scored = sorted(((similarity(spoken, n), n) for n in names), key=lambda x: -x[0])
    if not scored or scored[0][0] < threshold:
        return ("new", spoken.strip())
    best_score, best = scored[0]
    if best_score < 1.0 and len(scored) > 1:
        second_score, second = scored[1]
        if second_score >= threshold and best_score - second_score < 0.1:
            return ("ambiguous", [best, second])
    return ("match", best)
```

- [ ] **Step 5: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `8 passed`.

- [ ] **Step 6: Checkpoint (no commit)**

---

### Task 3: Entries API (expenses, settlements, people, history, settings)

**Files:**
- Create: `project_build/backend/questions.py` (history and balances part)
- Modify: `project_build/backend/main.py` (add imports and routes)
- Test: `project_build/backend/tests/test_entries.py`

**Interfaces:**
- Consumes: `money.my_share`, `money.balance`, `money.CENT`, `main.current_user`, `main.local_naive`
- Produces:
  - `questions.expense_dict(e, person_name) -> dict` with keys `kind="expense", id, amount, my_share, category, item, shop, person, paid_by, split, date, input_method`. Amounts are strings like `"250.00"`; `date` is ISO.
  - `questions.settlement_dict(s, person_name) -> dict` with keys `kind="settlement", id, amount, person, direction, date, input_method`
  - `questions.day_range(d_from: date, d_to: date) -> tuple[datetime, datetime]`
  - `questions.history(db, uid, date_from=None, date_to=None, limit=None) -> list[dict]`, newest first
  - `questions.balances(db, uid) -> list[{"id", "name", "balance": Decimal}]`, sorted by name
  - routes:
    - `PUT /api/settings`
    - `POST /api/expenses` (201)
    - `DELETE /api/expenses/{id}` (204)
    - `POST /api/settlements` (201)
    - `DELETE /api/settlements/{id}` (204)
    - `GET /api/history?date_from=&date_to=`
    - `GET /api/people -> [{"id", "name", "balance": "250.00"}]`
    - `POST /api/people {name}` (201, 409 if it exists)
  - expense body: `{amount, category, item?, shop?, person_id?, person_name?, paid_by, split, spent_at?, lat?, lng?, spoken_text?, input_method}`. `person_name` creates the person if needed.
  - settlement body: `{amount, person_id? | person_name?, direction, settled_at?, spoken_text?, input_method}`

- [ ] **Step 1: Write the failing tests**

`project_build/backend/tests/test_entries.py`:
```python
def test_expense_with_new_person_sets_share_and_balance(guest):
    r = guest.post("/api/expenses", json={"amount": "500", "category": "food", "item": "groceries",
                                          "person_name": "Ravi", "paid_by": "me", "split": "equal"})
    assert r.status_code == 201
    e = r.json()
    assert (e["amount"], e["my_share"], e["person"], e["split"]) == ("500.00", "250.00", "Ravi", "equal")
    people = guest.get("/api/people").json()
    assert [(p["name"], p["balance"]) for p in people] == [("Ravi", "250.00")]


def test_person_without_split_defaults_to_equal(guest):
    e = guest.post("/api/expenses", json={"amount": "100", "category": "food", "person_name": "Meena"}).json()
    assert (e["split"], e["my_share"]) == ("equal", "50.00")


def test_settlement_reduces_balance(guest):
    guest.post("/api/expenses", json={"amount": "500", "category": "food", "person_name": "Ravi", "split": "equal"})
    pid = guest.get("/api/people").json()[0]["id"]
    r = guest.post("/api/settlements", json={"amount": "200", "person_id": pid, "direction": "they_paid_me"})
    assert r.status_code == 201
    assert guest.get("/api/people").json()[0]["balance"] == "50.00"


def test_delete_removes_exactly_one(guest):
    ids = [guest.post("/api/expenses", json={"amount": a, "category": "food"}).json()["id"] for a in ("100", "200")]
    assert guest.delete(f"/api/expenses/{ids[0]}").status_code == 204
    left = [h["id"] for h in guest.get("/api/history").json() if h["kind"] == "expense"]
    assert left == [ids[1]]


def test_settlement_delete(guest):
    s = guest.post("/api/settlements", json={"amount": "50", "person_name": "Arjun", "direction": "i_paid_them"}).json()
    assert guest.delete(f"/api/settlements/{s['id']}").status_code == 204
    assert guest.get("/api/history").json() == []


def test_real_date_survives_round_trip(guest):
    guest.post("/api/expenses", json={"amount": "75", "category": "travel", "spent_at": "2026-09-03T08:15:00"})
    assert guest.get("/api/history").json()[0]["date"] == "2026-09-03T08:15:00"


def test_history_is_newest_first_and_mixed(guest):
    guest.post("/api/expenses", json={"amount": "10", "category": "food", "spent_at": "2026-10-01T09:00:00"})
    guest.post("/api/settlements", json={"amount": "5", "person_name": "Ravi", "direction": "they_paid_me",
                                         "settled_at": "2026-10-02T09:00:00"})
    kinds = [h["kind"] for h in guest.get("/api/history").json()]
    assert kinds == ["settlement", "expense"]


def test_history_date_filter(guest):
    guest.post("/api/expenses", json={"amount": "10", "category": "food", "spent_at": "2026-10-01T09:00:00"})
    guest.post("/api/expenses", json={"amount": "20", "category": "food", "spent_at": "2026-10-20T09:00:00"})
    rows = guest.get("/api/history", params={"date_from": "2026-10-10", "date_to": "2026-10-31"}).json()
    assert [r["amount"] for r in rows] == ["20.00"]


def test_two_users_are_isolated(make_guest):
    a, b = make_guest(), make_guest()
    e = a.post("/api/expenses", json={"amount": "300", "category": "food", "person_name": "Ravi"}).json()
    pid = a.get("/api/people").json()[0]["id"]
    assert b.get("/api/history").json() == []
    assert b.get("/api/people").json() == []
    assert b.delete(f"/api/expenses/{e['id']}").status_code == 404
    assert b.post("/api/settlements", json={"amount": "10", "person_id": pid, "direction": "they_paid_me"}).status_code == 404
    assert b.post("/api/expenses", json={"amount": "10", "category": "food", "person_id": pid}).status_code == 404
    assert len(a.get("/api/history").json()) == 1


def test_bad_amounts_and_categories_are_rejected(guest):
    assert guest.post("/api/expenses", json={"amount": "0", "category": "food"}).status_code == 422
    assert guest.post("/api/expenses", json={"amount": "12.345", "category": "food"}).status_code == 422
    assert guest.post("/api/expenses", json={"amount": "10", "category": "games"}).status_code == 422


def test_add_person_and_duplicate(guest):
    assert guest.post("/api/people", json={"name": "Meena"}).status_code == 201
    assert guest.post("/api/people", json={"name": "Meena"}).status_code == 409
    assert guest.get("/api/people").json()[0]["balance"] == "0.00"


def test_settings_update(guest):
    s = guest.put("/api/settings", json={"language": "ta-IN", "reminder_day": 5, "speech_rate": 0.7}).json()
    assert (s["language"], s["reminder_day"], s["speech_rate"]) == ("ta-IN", 5, 0.7)
    assert guest.put("/api/settings", json={"reminder_day": None}).json()["reminder_day"] is None
    assert guest.get("/api/settings").json()["language"] == "ta-IN"


def test_no_token_is_401(client):
    assert client.get("/api/history").status_code == 401
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest tests/test_entries.py -q`
Expected: failures with `404 Not Found` and `405` (the routes don't exist yet).

- [ ] **Step 3: Write `questions.py` (history and balances part)**

```python
"""Fixed, parameterised queries. Every number the app says comes from here."""
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

import money
from models import Expense, Person, Settlement


def day_range(d_from: date, d_to: date) -> tuple[datetime, datetime]:
    return datetime.combine(d_from, time.min), datetime.combine(d_to, time.max)


def expense_dict(e: Expense, person_name: str | None) -> dict:
    return {"kind": "expense", "id": e.id, "amount": str(e.amount), "my_share": str(e.my_share),
            "category": e.category, "item": e.item, "shop": e.shop, "person": person_name,
            "paid_by": e.paid_by, "split": e.split, "date": e.spent_at.isoformat(),
            "input_method": e.input_method}


def settlement_dict(s: Settlement, person_name: str | None) -> dict:
    return {"kind": "settlement", "id": s.id, "amount": str(s.amount), "person": person_name,
            "direction": s.direction, "date": s.settled_at.isoformat(), "input_method": s.input_method}


def history(db: Session, uid: int, date_from: date | None = None, date_to: date | None = None,
            limit: int | None = None) -> list[dict]:
    names = dict(db.execute(select(Person.id, Person.name).where(Person.user_id == uid)).all())
    eq = select(Expense).where(Expense.user_id == uid).order_by(Expense.spent_at.desc())
    sq = select(Settlement).where(Settlement.user_id == uid).order_by(Settlement.settled_at.desc())
    if date_from:
        eq = eq.where(Expense.spent_at >= day_range(date_from, date_from)[0])
        sq = sq.where(Settlement.settled_at >= day_range(date_from, date_from)[0])
    if date_to:
        eq = eq.where(Expense.spent_at <= day_range(date_to, date_to)[1])
        sq = sq.where(Settlement.settled_at <= day_range(date_to, date_to)[1])
    if limit:
        eq, sq = eq.limit(limit), sq.limit(limit)
    items = [expense_dict(e, names.get(e.person_id)) for e in db.scalars(eq)]
    items += [settlement_dict(s, names.get(s.person_id)) for s in db.scalars(sq)]
    items.sort(key=lambda x: x["date"], reverse=True)
    return items[:limit] if limit else items


def balances(db: Session, uid: int) -> list[dict]:
    """[{id, name, balance}] where balance > 0 means they owe the user."""
    people = db.scalars(select(Person).where(Person.user_id == uid).order_by(Person.name)).all()
    exp = db.execute(select(Expense.person_id, Expense.amount, Expense.my_share, Expense.paid_by)
                     .where(Expense.user_id == uid, Expense.person_id.is_not(None))).all()
    st = db.execute(select(Settlement.person_id, Settlement.amount, Settlement.direction)
                    .where(Settlement.user_id == uid)).all()
    # ponytail: filters in Python per person, O(people x rows); group in SQL if a user ever has thousands of entries
    return [{"id": p.id, "name": p.name,
             "balance": money.balance([(a, s, pb) for pid, a, s, pb in exp if pid == p.id],
                                      [(a, d) for pid, a, d in st if pid == p.id]).quantize(money.CENT)}
            for p in people]
```

- [ ] **Step 4: Add the routes to `main.py`**

Replace the import block at the top of `main.py` with:
```python
import hashlib
import secrets
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import db as cfg
import money
import questions
from db import Base, engine, get_db
from models import Expense, Person, Settlement, User
```

Below the existing `Lang = ...` line, add:
```python
Category = Literal["food", "travel", "bills", "health", "shopping", "other"]
Amount = Annotated[Decimal, Field(gt=0, le=Decimal("100000000"), decimal_places=2)]
Text60 = Annotated[str | None, Field(default=None, max_length=60)]
```

Append to the end of `main.py`:
```python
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
    amount: Amount
    category: Category = "other"
    item: Text60 = None
    shop: Text60 = None
    person_id: int | None = None
    person_name: str | None = Field(None, max_length=50)
    paid_by: Literal["me", "them"] = "me"
    split: Literal["none", "equal", "full"] = "none"
    spent_at: datetime | None = None
    lat: float | None = None
    lng: float | None = None
    spoken_text: str | None = Field(None, max_length=500)
    input_method: Literal["voice", "touch"] = "touch"


class SettlementIn(BaseModel):
    amount: Amount
    person_id: int | None = None
    person_name: str | None = Field(None, max_length=50)
    direction: Literal["they_paid_me", "i_paid_them"]
    settled_at: datetime | None = None
    spoken_text: str | None = Field(None, max_length=500)
    input_method: Literal["voice", "touch"] = "touch"


class PersonIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)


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
    person = resolve_person(db, user, body.person_id, body.person_name)
    split = body.split if person else "none"
    if person and split == "none":
        split = "equal"
    paid_by = body.paid_by if person else "me"
    amount = body.amount.quantize(money.CENT)
    e = Expense(user_id=user.id, amount=amount, my_share=money.my_share(amount, person is not None, paid_by, split),
                category=body.category, item=body.item, shop=body.shop,
                person_id=person.id if person else None, paid_by=paid_by, split=split,
                spent_at=local_naive(body.spent_at), lat=body.lat, lng=body.lng,
                spoken_text=body.spoken_text, input_method=body.input_method)
    db.add(e)
    db.commit()
    return questions.expense_dict(e, person.name if person else None)


@app.delete("/api/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Expense, expense_id, user))
    db.commit()


@app.post("/api/settlements", status_code=201)
def add_settlement(body: SettlementIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    person = resolve_person(db, user, body.person_id, body.person_name)
    if person is None:
        raise HTTPException(422, "A settlement needs a person")
    s = Settlement(user_id=user.id, person_id=person.id, amount=body.amount.quantize(money.CENT),
                   direction=body.direction, settled_at=local_naive(body.settled_at),
                   spoken_text=body.spoken_text, input_method=body.input_method)
    db.add(s)
    db.commit()
    return questions.settlement_dict(s, person.name)


@app.delete("/api/settlements/{settlement_id}", status_code=204)
def delete_settlement(settlement_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Settlement, settlement_id, user))
    db.commit()


@app.get("/api/history")
def get_history(date_from: date | None = None, date_to: date | None = None,
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    return questions.history(db, user.id, date_from, date_to)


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
```

- [ ] **Step 5: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `21 passed`.

- [ ] **Step 6: Checkpoint (no commit)**

---

### Task 4: Sentences, stub understanding, and the voice-turn logic (`templates.py`, `understand.py` part 1, `dialog.py`)

**Files:**
- Create: `project_build/backend/templates.py`, `project_build/backend/dialog.py`, `project_build/backend/understand.py`
- Test: `project_build/backend/tests/test_dialog.py`

**Interfaces:**
- Consumes: `money.CENT`, `money.my_share`, `money.match_name`
- Produces:
  - `templates.LANGS`, `templates.T` (dict key -> lang -> format string)
  - `templates.t(key, lang, **kw) -> str`
  - `templates.format_inr(amount) -> str`, e.g. `"1,00,000"` or `"1,250.50"`, no ₹ sign
  - `templates.rupees(amount, lang) -> str`, e.g. `"1,200 rupees"`
  - `templates.ordinal(n) -> str`
  - `templates.category_word(cat, lang) -> str`
  - `templates.confirm_text(draft, lang) -> str`
  - `templates.big_check_text(draft, lang) -> str`
  - `templates.ask_text(field, lang) -> str`, where field is `amount` or `person`
  - `templates.month_sentence(total: Decimal, lang) -> str`
  - `templates.reminder(today: date, owed: list[{"name", "balance"}], lang) -> str`
  - `understand.Parsed` (Pydantic): `intent` plus optional `amount: float`, `item`, `category`, `shop`, `person`, `paid_by`, `split`, `direction`, `date_from`, `date_to` (ISO strings)
  - `understand.INTENTS`, `understand.CATEGORIES`
  - `understand.stub_parse(text: str, people: list[str], today: date) -> Parsed`
  - `dialog.quick_yes_no(text) -> "yes" | "no" | None`
  - `dialog.has_field(parsed, field) -> bool`
  - `dialog.merge(draft: dict | None, parsed: Parsed, kind: str | None = None) -> dict`. Amount is stored as a string like `"500.00"`; setting `person` clears `person_ok`.
  - `dialog.complete(draft: dict, people: list[str]) -> {"draft": dict, "missing": list[str], "choices": list[str]}`
- Draft dict keys: `kind` ("expense" | "settlement"), `amount` (str), `item`, `category`, `shop`, `person`, `person_ok` (bool), `paid_by`, `split`, `direction`, `spoken_text`.

- [ ] **Step 1: Write the failing tests**

`project_build/backend/tests/test_dialog.py`:
```python
from datetime import date
from decimal import Decimal as D

import dialog
import templates
from understand import Parsed, stub_parse

SIMPLE = {"kind": "expense", "amount": "1200.00", "item": "groceries", "category": "food",
          "shop": "City Mart", "person": None, "paid_by": "me", "split": "none"}


def test_format_inr():
    assert templates.format_inr(D("100000")) == "1,00,000"
    assert templates.format_inr(D("1200.00")) == "1,200"
    assert templates.format_inr(D("1250.5")) == "1,250.50"
    assert templates.format_inr(D("450")) == "450"
    assert templates.format_inr(D("12345678")) == "1,23,45,678"
    assert templates.format_inr(D("-450.00")) == "-450"


def test_confirm_simple():
    assert templates.confirm_text(SIMPLE, "en-IN") == \
        "You paid 1,200 rupees for groceries at City Mart. Shall I save it?"


def test_confirm_shared():
    d = {"kind": "expense", "amount": "500.00", "item": "groceries", "category": "food",
         "person": "Ravi", "paid_by": "me", "split": "equal"}
    assert templates.confirm_text(d, "en-IN") == \
        "You paid 500 rupees for groceries. Ravi owes you 250 rupees. Shall I save it?"


def test_confirm_they_paid_full():
    d = {"kind": "expense", "amount": "300.00", "item": "medicine", "category": "health",
         "person": "Meena", "paid_by": "them", "split": "full"}
    assert templates.confirm_text(d, "en-IN") == \
        "Meena paid 300 rupees for medicine. You owe Meena 300 rupees. Shall I save it?"


def test_confirm_settlement():
    d = {"kind": "settlement", "amount": "200.00", "person": "Ravi", "direction": "they_paid_me"}
    assert templates.confirm_text(d, "en-IN") == "Ravi paid you back 200 rupees. Shall I save it?"


def test_hindi_confirm_uses_word_not_symbol():
    text = templates.confirm_text(SIMPLE, "hi-IN")
    assert "₹" not in text and "1,200 रुपये" in text and "City Mart" in text


def test_every_language_has_every_key():
    for key, by_lang in templates.T.items():
        assert set(templates.LANGS) <= set(by_lang), key
    for cat, by_lang in templates.CATEGORY_WORDS.items():
        assert set(templates.LANGS) <= set(by_lang), cat


def test_reminder_sentence():
    owed = [{"name": "Ravi", "balance": D("-450.00")}]
    assert templates.reminder(date(2026, 12, 1), owed, "en-IN") == "It is the 1st. You owe Ravi 450 rupees."


def test_quick_yes_no():
    assert dialog.quick_yes_no("Yes, save it") == "yes"
    assert dialog.quick_yes_no("haan") == "yes"
    assert dialog.quick_yes_no("అవును") == "yes"
    assert dialog.quick_yes_no("नहीं") == "no"
    assert dialog.quick_yes_no("that's not right") is None
    assert dialog.quick_yes_no("maybe later") is None


def test_merge_sets_amount_and_resets_person_ok():
    d = dialog.merge({"kind": "expense", "person": "Ravi", "person_ok": True},
                     Parsed(intent="add_expense", amount=500, person="Meena"))
    assert d["amount"] == "500.00" and d["person"] == "Meena" and "person_ok" not in d
    assert dialog.merge({}, Parsed(intent="add_expense", amount=-5), "expense") == {"kind": "expense"}


def test_complete_defaults():
    c = dialog.complete({"kind": "expense", "amount": "100.00"}, [])
    assert c["missing"] == [] and c["choices"] == []
    assert (c["draft"]["category"], c["draft"]["paid_by"], c["draft"]["split"]) == ("other", "me", "none")


def test_complete_missing_amount():
    assert dialog.complete({"kind": "expense", "category": "food"}, [])["missing"] == ["amount"]
    assert dialog.complete({"kind": "expense", "amount": "abc"}, [])["missing"] == ["amount"]


def test_complete_ambiguous_person():
    c = dialog.complete({"kind": "expense", "amount": "300.00", "person": "Ravin"}, ["Ravi", "Ravindra"])
    assert c["choices"] == ["Ravi", "Ravindra"]


def test_complete_fuzzy_person():
    c = dialog.complete({"kind": "expense", "amount": "300.00", "person": "Ravee"}, ["Ravi", "Meena"])
    assert (c["draft"]["person"], c["draft"]["person_ok"], c["draft"]["split"]) == ("Ravi", True, "equal")


def test_complete_settlement_needs_person():
    c = dialog.complete({"kind": "settlement", "amount": "200.00"}, [])
    assert c["missing"] == ["person"] and c["draft"]["direction"] == "they_paid_me"


TODAY = date(2026, 11, 20)  # a Friday


def test_stub_expense():
    p = stub_parse("I paid 1,200 rupees for groceries at City Mart", [], TODAY)
    assert (p.intent, p.amount, p.item, p.category, p.shop, p.person) == \
        ("add_expense", 1200, "groceries", "food", "City Mart", None)


def test_stub_shared():
    p = stub_parse("I paid 500 for groceries with Ravi", ["Ravi"], TODAY)
    assert (p.person, p.paid_by, p.split) == ("Ravi", "me", "equal")


def test_stub_settlement():
    p = stub_parse("Ravi paid me back 200", ["Ravi"], TODAY)
    assert (p.intent, p.person, p.amount, p.direction) == ("add_settlement", "Ravi", 200, "they_paid_me")


def test_stub_questions():
    p = stub_parse("How much did I spend at City Mart last week?", [], TODAY)
    assert (p.intent, p.shop, p.date_from, p.date_to) == ("ask_spend_total", "City Mart", "2026-11-09", "2026-11-15")
    assert stub_parse("What will I spend on groceries next month?", [], TODAY).intent == "ask_forecast"
    assert stub_parse("What will I spend on groceries next month?", [], TODAY).category == "food"
    assert stub_parse("How much do I owe?", [], TODAY).intent == "ask_owe"
    assert stub_parse("What did I spend the most on this month?", [], TODAY).intent == "ask_top_category"


def test_stub_simple_words():
    assert stub_parse("undo", [], TODAY).intent == "undo"
    assert stub_parse("Say that again", [], TODAY).intent == "repeat"
    assert stub_parse("blah blah", [], TODAY).intent == "unknown"
    assert stub_parse("Ravindra", ["Ravi"], TODAY).person == "Ravindra"
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest tests/test_dialog.py -q`
Expected: `ModuleNotFoundError: No module named 'dialog'`.

- [ ] **Step 3: Write `templates.py`**

```python
"""Every fixed sentence the app speaks, in the 5 languages.
NOTE: the Hindi, Telugu, Tamil and Malayalam text was written without a native speaker; have one check it."""
from datetime import date
from decimal import Decimal

import money

LANGS = ["en-IN", "hi-IN", "te-IN", "ta-IN", "ml-IN"]

T = {
    "rupees": {"en-IN": "rupees", "hi-IN": "रुपये", "te-IN": "రూపాయలు", "ta-IN": "ரூபாய்", "ml-IN": "രൂപ"},
    "you_paid": {
        "en-IN": "You paid {amount} for {what}{shop_part}",
        "hi-IN": "आपने {shop_part}{what} के लिए {amount} दिए",
        "te-IN": "మీరు {shop_part}{what} కోసం {amount} చెల్లించారు",
        "ta-IN": "நீங்கள் {shop_part}{what} செலவுக்காக {amount} செலுத்தினீர்கள்",
        "ml-IN": "നിങ്ങൾ {shop_part}{what} ചെലവിനായി {amount} നൽകി",
    },
    "they_paid": {
        "en-IN": "{person} paid {amount} for {what}{shop_part}",
        "hi-IN": "{person} ने {shop_part}{what} के लिए {amount} दिए",
        "te-IN": "{person} {shop_part}{what} కోసం {amount} చెల్లించారు",
        "ta-IN": "{person} {shop_part}{what} செலவுக்காக {amount} செலுத்தினார்",
        "ml-IN": "{person} {shop_part}{what} ചെലവിനായി {amount} നൽകി",
    },
    "shop_part": {"en-IN": " at {shop}", "hi-IN": "{shop} पर ", "te-IN": "{shop} లో ",
                  "ta-IN": "{shop} இல் ", "ml-IN": "{shop} ൽ "},
    "they_owe": {
        "en-IN": "{person} owes you {amount}",
        "hi-IN": "{person} को आपको {amount} देने हैं",
        "te-IN": "{person} మీకు {amount} ఇవ్వాలి",
        "ta-IN": "{person} உங்களுக்கு {amount} தர வேண்டும்",
        "ml-IN": "{person} നിങ്ങൾക്ക് {amount} തരാനുണ്ട്",
    },
    "you_owe": {
        "en-IN": "You owe {person} {amount}",
        "hi-IN": "आपको {person} को {amount} देने हैं",
        "te-IN": "మీరు {person} కి {amount} ఇవ్వాలి",
        "ta-IN": "நீங்கள் {person} க்கு {amount} தர வேண்டும்",
        "ml-IN": "നിങ്ങൾ {person} ന് {amount} കൊടുക്കാനുണ്ട്",
    },
    "shall_save": {"en-IN": "Shall I save it?", "hi-IN": "क्या मैं इसे सेव करूँ?", "te-IN": "దీన్ని సేవ్ చేయమంటారా?",
                   "ta-IN": "இதை சேமிக்கட்டுமா?", "ml-IN": "ഇത് സേവ് ചെയ്യട്ടെ?"},
    "settle_they": {
        "en-IN": "{person} paid you back {amount}",
        "hi-IN": "{person} ने आपको {amount} वापस दिए",
        "te-IN": "{person} మీకు {amount} తిరిగి ఇచ్చారు",
        "ta-IN": "{person} உங்களுக்கு {amount} திருப்பிக் கொடுத்தார்",
        "ml-IN": "{person} നിങ്ങൾക്ക് {amount} തിരികെ തന്നു",
    },
    "settle_you": {
        "en-IN": "You paid {person} back {amount}",
        "hi-IN": "आपने {person} को {amount} वापस दिए",
        "te-IN": "మీరు {person} కి {amount} తిరిగి ఇచ్చారు",
        "ta-IN": "நீங்கள் {person} க்கு {amount} திருப்பிக் கொடுத்தீர்கள்",
        "ml-IN": "നിങ്ങൾ {person} ന് {amount} തിരികെ കൊടുത്തു",
    },
    "ask_amount": {"en-IN": "How much was it?", "hi-IN": "कितने पैसे थे?", "te-IN": "ఎంత అయింది?",
                   "ta-IN": "எவ்வளவு ஆனது?", "ml-IN": "എത്ര രൂപയായി?"},
    "ask_person": {"en-IN": "Who was it with?", "hi-IN": "किसके साथ?", "te-IN": "ఎవరితో?",
                   "ta-IN": "யாருடன்?", "ml-IN": "ആരുടെ കൂടെ?"},
    "big_check": {"en-IN": "That is {amount}. Is that right?", "hi-IN": "यह {amount} है। क्या यह सही है?",
                  "te-IN": "ఇది {amount}. సరైనదేనా?", "ta-IN": "இது {amount}. சரியா?",
                  "ml-IN": "ഇത് {amount} ആണ്. ശരിയാണോ?"},
    "not_heard": {
        "en-IN": "Sorry, I could not hear that. Please try again.",
        "hi-IN": "माफ़ कीजिए, मैं सुन नहीं पाया। फिर से बोलिए।",
        "te-IN": "క్షమించండి, నాకు వినపడలేదు. మళ్ళీ చెప్పండి.",
        "ta-IN": "மன்னிக்கவும், கேட்கவில்லை. மீண்டும் சொல்லுங்கள்.",
        "ml-IN": "ക്ഷമിക്കണം, കേട്ടില്ല. ഒന്നുകൂടി പറയൂ.",
    },
    "not_understood": {
        "en-IN": "Sorry, I did not understand. Please say it again.",
        "hi-IN": "माफ़ कीजिए, मैं समझ नहीं पाया। फिर से बोलिए।",
        "te-IN": "క్షమించండి, నాకు అర్థం కాలేదు. మళ్ళీ చెప్పండి.",
        "ta-IN": "மன்னிக்கவும், புரியவில்லை. மீண்டும் சொல்லுங்கள்.",
        "ml-IN": "ക്ഷമിക്കണം, മനസ്സിലായില്ല. ഒന്നുകൂടി പറയൂ.",
    },
    "which_person": {"en-IN": "Did you mean {a} or {b}?", "hi-IN": "आपका मतलब {a} है या {b}?",
                     "te-IN": "మీ ఉద్దేశం {a} నా లేక {b} నా?", "ta-IN": "நீங்கள் சொன்னது {a} ஆ அல்லது {b} ஆ?",
                     "ml-IN": "{a} ആണോ {b} ആണോ ഉദ്ദേശിച്ചത്?"},
    "month_spent": {"en-IN": "This month you spent {amount}.", "hi-IN": "इस महीने आपने {amount} खर्च किए।",
                    "te-IN": "ఈ నెల మీరు {amount} ఖర్చు చేశారు.", "ta-IN": "இந்த மாதம் நீங்கள் {amount} செலவு செய்தீர்கள்.",
                    "ml-IN": "ഈ മാസം നിങ്ങൾ {amount} ചെലവാക്കി."},
    "month_nothing": {"en-IN": "You have not spent anything this month.", "hi-IN": "इस महीने अभी तक कोई खर्च नहीं है।",
                      "te-IN": "ఈ నెల ఇంకా ఖర్చులు లేవు.", "ta-IN": "இந்த மாதம் இன்னும் செலவு இல்லை.",
                      "ml-IN": "ഈ മാസം ഇതുവരെ ചെലവുകളില്ല."},
    "reminder_intro": {"en-IN": "It is the {day}.", "hi-IN": "आज {day} तारीख है।", "te-IN": "ఈ రోజు {day} వ తేదీ.",
                       "ta-IN": "இன்று தேதி {day}.", "ml-IN": "ഇന്ന് {day} ആം തീയതിയാണ്."},
    "help": {
        "en-IN": "You can say: I paid 200 for milk. Or ask: How much did I spend this month?",
        "hi-IN": "आप बोल सकते हैं: मैंने दूध के लिए 200 दिए। या पूछिए: इस महीने मैंने कितना खर्च किया?",
        "te-IN": "మీరు ఇలా చెప్పవచ్చు: పాల కోసం 200 చెల్లించాను. లేదా అడగండి: ఈ నెల ఎంత ఖర్చు చేశాను?",
        "ta-IN": "நீங்கள் சொல்லலாம்: பாலுக்கு 200 கொடுத்தேன். அல்லது கேளுங்கள்: இந்த மாதம் எவ்வளவு செலவு செய்தேன்?",
        "ml-IN": "നിങ്ങൾക്ക് പറയാം: പാലിന് 200 കൊടുത്തു. അല്ലെങ്കിൽ ചോദിക്കാം: ഈ മാസം എത്ര ചെലവായി?",
    },
}

CATEGORY_WORDS = {
    "food": {"en-IN": "food", "hi-IN": "खाना", "te-IN": "ఆహారం", "ta-IN": "உணவு", "ml-IN": "ഭക്ഷണം"},
    "travel": {"en-IN": "travel", "hi-IN": "सफ़र", "te-IN": "ప్రయాణం", "ta-IN": "பயணம்", "ml-IN": "യാത്ര"},
    "bills": {"en-IN": "bills", "hi-IN": "बिल", "te-IN": "బిల్లులు", "ta-IN": "பில்கள்", "ml-IN": "ബില്ലുകൾ"},
    "health": {"en-IN": "health", "hi-IN": "दवा-इलाज", "te-IN": "ఆరోగ్యం", "ta-IN": "மருத்துவம்", "ml-IN": "ആരോഗ്യം"},
    "shopping": {"en-IN": "shopping", "hi-IN": "खरीदारी", "te-IN": "షాపింగ్", "ta-IN": "ஷாப்பிங்", "ml-IN": "ഷോപ്പിംഗ്"},
    "other": {"en-IN": "other things", "hi-IN": "दूसरी चीज़ें", "te-IN": "ఇతర ఖర్చులు", "ta-IN": "மற்றவை", "ml-IN": "മറ്റുള്ളവ"},
}


def t(key: str, lang: str, **kw) -> str:
    return T[key].get(lang, T[key]["en-IN"]).format(**kw)


def format_inr(amount) -> str:
    """Indian digit grouping without the ₹ sign: 100000 -> '1,00,000', 1250.5 -> '1,250.50'."""
    q = Decimal(amount).quantize(money.CENT)
    whole, frac = divmod(abs(q), 1)
    s = str(int(whole))
    if len(s) > 3:
        head, groups = s[:-3], [s[-3:]]
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + groups)
    if frac:
        s += f".{int(frac * 100):02d}"
    return ("-" if q < 0 else "") + s


def rupees(amount, lang: str) -> str:
    return f"{format_inr(amount)} {T['rupees'][lang]}"


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def category_word(category: str, lang: str) -> str:
    return CATEGORY_WORDS.get(category, CATEGORY_WORDS["other"])[lang]


def join_sentences(parts: list[str], lang: str) -> str:
    stop = "।" if lang == "hi-IN" else "."
    return " ".join(p if p.endswith(("?", ".", "।")) else p + stop for p in parts)


def confirm_text(d: dict, lang: str) -> str:
    amount = Decimal(d["amount"])
    person = d.get("person")
    if d.get("kind") == "settlement":
        key = "settle_they" if d.get("direction") == "they_paid_me" else "settle_you"
        return join_sentences([t(key, lang, person=person, amount=rupees(amount, lang)), t("shall_save", lang)], lang)
    what = d.get("item") or category_word(d.get("category") or "other", lang)
    shop_part = t("shop_part", lang, shop=d["shop"]) if d.get("shop") else ""
    paid_by = d.get("paid_by") or "me"
    main = t("they_paid" if person and paid_by == "them" else "you_paid", lang,
             person=person, amount=rupees(amount, lang), what=what, shop_part=shop_part)
    parts = [main]
    if person:
        share = money.my_share(amount, True, paid_by, d.get("split") or "equal")
        if paid_by == "me":
            parts.append(t("they_owe", lang, person=person, amount=rupees(amount - share, lang)))
        else:
            parts.append(t("you_owe", lang, person=person, amount=rupees(share, lang)))
    parts.append(t("shall_save", lang))
    return join_sentences(parts, lang)


def big_check_text(d: dict, lang: str) -> str:
    return t("big_check", lang, amount=rupees(Decimal(d["amount"]), lang))


def ask_text(field: str, lang: str) -> str:
    return t(f"ask_{field}", lang)


def month_sentence(total: Decimal, lang: str) -> str:
    return t("month_spent", lang, amount=rupees(total, lang)) if total > 0 else t("month_nothing", lang)


def reminder(today: date, owed: list[dict], lang: str) -> str:
    day = ordinal(today.day) if lang == "en-IN" else str(today.day)
    top = sorted(owed, key=lambda b: b["balance"])[:3]  # biggest debt first
    return join_sentences([t("reminder_intro", lang, day=day)] +
                          [t("you_owe", lang, person=b["name"], amount=rupees(-b["balance"], lang)) for b in top], lang)
```

- [ ] **Step 4: Write `understand.py` (part 1: the shape and the English stub)**

```python
"""Turns a transcript into structured fields, and writes answer sentences.
Real mode uses Claude (added in Task 6). Stub mode uses a small English-only parser, for tests and key-less development."""
import re
from datetime import date, timedelta
from typing import Literal, Optional

from pydantic import BaseModel

INTENTS = ("add_expense", "add_settlement", "ask_spend_total", "ask_top_category", "ask_compare_last_month",
           "ask_forecast", "ask_owe", "confirm_yes", "confirm_no", "undo", "repeat", "help", "unknown")
CATEGORIES = ("food", "travel", "bills", "health", "shopping", "other")


class Parsed(BaseModel):
    intent: Literal[INTENTS]
    amount: Optional[float] = None
    item: Optional[str] = None
    category: Optional[Literal[CATEGORIES]] = None
    shop: Optional[str] = None
    person: Optional[str] = None
    paid_by: Optional[Literal["me", "them"]] = None
    split: Optional[Literal["none", "equal", "full"]] = None
    direction: Optional[Literal["they_paid_me", "i_paid_them"]] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None


STUB_CATEGORY_WORDS = {
    "food": ["grocer", "vegetable", "sabzi", "milk", "food", "lunch", "dinner", "restaurant", "kirana"],
    "travel": ["auto", "bus", "train", "taxi", "petrol", "uber", "metro"],
    "bills": ["electric", "phone", "gas", "water", "rent", "bill"],
    "health": ["medicine", "doctor", "hospital", "pharmacy"],
    "shopping": ["cloth", "shirt", "saree", "shoes", "shopping"],
}
STUB_SIMPLE = {"yes": "confirm_yes", "no": "confirm_no", "undo": "undo", "cancel that": "undo",
               "say that again": "repeat", "repeat": "repeat", "help": "help", "what can i say": "help"}
NOT_NAMES = {"How", "What", "Did", "Does", "Do", "Who", "Yes", "No", "Paid", "Say"}


def stub_parse(text: str, people: list[str], today: date) -> Parsed:
    """English-only stand-in for Claude. ponytail: regexes, good enough for tests and typing in stub mode only."""
    raw = text.strip()
    t = raw.lower()
    if t.rstrip(".!?") in STUB_SIMPLE:
        return Parsed(intent=STUB_SIMPLE[t.rstrip(".!?")])
    m = re.search(r"\d[\d,]*(?:\.\d+)?", t)
    amount = float(m.group().replace(",", "")) if m else None
    shop_m = re.search(r"\bat ((?:[A-Z][\w']*\s?)+)", raw)
    shop = shop_m.group(1).strip() if shop_m else None
    shop_words = set(shop.split()) if shop else set()
    person = next((n for n in re.findall(r"\b[A-Z][a-z]+\b", raw) if n not in shop_words and n not in NOT_NAMES), None)
    category = next((c for c, words in STUB_CATEGORY_WORDS.items() if any(w in t for w in words)), None)
    item_m = re.search(r"\bfor ([a-z][a-z ]*?)(?= at | with |[,.?!]|$)", t)
    item = item_m.group(1).strip() if item_m else None

    if t.startswith(("how", "what", "did", "who", "does", "do ")):
        if "owe" in t:
            intent = "ask_owe"
        elif "next month" in t or " will " in f" {t} ":
            intent = "ask_forecast"
        elif "last month" in t and ("more" in t or "less" in t):
            intent = "ask_compare_last_month"
        elif "most" in t:
            intent = "ask_top_category"
        else:
            intent = "ask_spend_total"
        date_from = date_to = None
        if "last week" in t:
            monday = today - timedelta(days=today.weekday())
            date_from, date_to = (monday - timedelta(days=7)).isoformat(), (monday - timedelta(days=1)).isoformat()
        return Parsed(intent=intent, category=category, shop=shop, person=person, date_from=date_from, date_to=date_to)
    if "back" in t and person:
        direction = "i_paid_them" if t.startswith("i ") else "they_paid_me"
        return Parsed(intent="add_settlement", amount=amount, person=person, direction=direction)
    if amount is not None or re.search(r"\b(paid|bought|spent|gave)\b", t):
        paid_by = "them" if person and t.startswith(person.lower()) else "me"
        split = ("full" if "all of it" in t or "owes all" in t else "equal") if person else None
        return Parsed(intent="add_expense", amount=amount, item=item, category=category, shop=shop,
                      person=person, paid_by=paid_by, split=split)
    if person and len(raw.split()) <= 2:
        return Parsed(intent="unknown", person=person)
    return Parsed(intent="unknown")
```

- [ ] **Step 5: Write `dialog.py`**

```python
"""One voice turn's logic without audio or HTTP: yes/no words, merging parsed fields into the draft,
filling defaults, matching the person, and finding what's still missing."""
from decimal import Decimal, InvalidOperation

import money

YES = {"yes", "yeah", "yep", "ok", "okay", "sure", "correct", "right", "save", "haan", "han", "haa", "ha", "ji",
       "theek", "sahi", "हाँ", "हां", "जी", "ठीक", "सही", "avunu", "sare", "అవును", "సరే", "aamaa", "aama", "sari",
       "ஆமா", "ஆமாம்", "சரி", "athe", "shari", "sheri", "അതെ", "ശരി", "ഉവ്വ്"}
NO = {"no", "nope", "not", "wrong", "nahi", "nahin", "na", "galat", "नहीं", "ना", "गलत", "vaddu", "kaadu", "ledu",
      "వద్దు", "కాదు", "లేదు", "illa", "illai", "venda", "இல்லை", "வேண்டாம்", "alla", "വേണ്ട", "ഇല്ല", "അല്ല"}
FIELDS = ("amount", "item", "category", "shop", "person", "paid_by", "split", "direction")


def quick_yes_no(text: str):
    """Answer a yes/no reply from a word list, so the common case needs no Claude call. None = unclear."""
    tokens = {w.strip(".,!?।\"'") for w in text.lower().split()}
    yes, no = bool(tokens & YES), bool(tokens & NO)
    if yes and not no:
        return "yes"
    if no and not yes:
        return "no"
    return None


def has_field(parsed, field: str) -> bool:
    return getattr(parsed, field, None) is not None


def _clean_amount(value):
    try:
        amount = Decimal(str(value)).quantize(money.CENT)
    except (InvalidOperation, ValueError):
        return None
    return str(amount) if amount > 0 else None


def merge(draft: dict | None, parsed, kind: str | None = None) -> dict:
    d = dict(draft or {})
    if kind:
        d["kind"] = kind
    for field in FIELDS:
        value = getattr(parsed, field)
        if value is None:
            continue
        if field == "amount":
            value = _clean_amount(value)
            if value is None:
                continue
        if field == "person":
            d.pop("person_ok", None)
        d[field] = value
    return d


def complete(draft: dict, people: list[str]) -> dict:
    d = dict(draft)
    d["amount"] = _clean_amount(d["amount"]) if d.get("amount") else None
    choices = []
    if d.get("person") and not d.get("person_ok"):
        kind, value = money.match_name(d["person"], people)
        if kind == "ambiguous":
            choices = value
        else:
            d["person"], d["person_ok"] = value, True
    if d.get("kind") == "settlement":
        d["direction"] = d.get("direction") or "they_paid_me"
        missing = [f for f in ("person", "amount") if not d.get(f)]
    else:
        d["kind"] = "expense"
        d["category"] = d.get("category") or "other"
        if d.get("person"):
            d["paid_by"] = d.get("paid_by") or "me"
            d["split"] = d.get("split") if d.get("split") in ("equal", "full") else "equal"
        else:
            d["paid_by"], d["split"] = "me", "none"
        missing = [] if d.get("amount") else ["amount"]
    return {"draft": d, "missing": missing, "choices": choices}
```

- [ ] **Step 6: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `41 passed`.

- [ ] **Step 7: Checkpoint (no commit)**

---

### Task 5: Questions and the home sentence (`questions.py` part 2, `GET /api/home`)

**Files:**
- Modify: `project_build/backend/questions.py` (add imports and functions)
- Modify: `project_build/backend/main.py` (add the `/api/home` route)
- Test: `project_build/backend/tests/test_questions.py`

**Interfaces:**
- Consumes: `templates.format_inr`, `templates.month_sentence`, `money.match_name`, `understand.Parsed`
- Produces:
  - `questions.month_start(d) -> date`, `questions.add_months(d, n) -> date` (first day of that month)
  - `questions.spend_total(db, uid, d_from, d_to, category=None, shop=None) -> Decimal` (sum of `my_share`)
  - `questions.by_category(db, uid, d_from, d_to) -> list[tuple[str, Decimal]]`, biggest first
  - `questions.forecast(db, uid, category, today) -> {"enough_data": True, "last_three_months": [str x3], "estimate": str} | {"enough_data": False, "entries_since": iso | None}`
  - `questions.match_shop(db, uid, shop) -> str | None`
  - `questions.answer(db, uid, parsed, today) -> dict`. Facts are JSON-safe, amounts are `format_inr` strings, and `question` is one of `spend_total`, `top_category`, `compare_last_month`, `forecast_next_month`, `owe`.
  - `GET /api/home -> {"sentence", "month_total", "recent": [3 history dicts], "reminder": null}` (Task 7 fills `reminder`)

- [ ] **Step 1: Write the failing tests**

`project_build/backend/tests/test_questions.py`:
```python
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import select

import main
import questions
from db import SessionLocal
from models import User
from understand import Parsed

TODAY = date(2026, 11, 20)  # Friday; "last week" = 9-15 Nov


def uid_of(c):
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.token_hash == main.hash_token(c.token)))


def add(c, amount, category, when, **kw):
    r = c.post("/api/expenses", json={"amount": amount, "category": category, "spent_at": when, **kw})
    assert r.status_code == 201, r.text


@pytest.fixture
def uid(guest):
    for m in (8, 9, 10):
        add(guest, "3000", "food", f"2026-{m:02d}-10T10:00:00", shop="City Mart")
        add(guest, "500", "travel", f"2026-{m:02d}-12T10:00:00")
    add(guest, "1200", "food", "2026-11-12T10:00:00", shop="City Mart")
    add(guest, "400", "health", "2026-11-18T10:00:00")
    add(guest, "1000", "food", "2026-11-05T10:00:00", person_name="Ravi", split="equal")  # my share 500
    return uid_of(guest)


def test_spend_total_this_month(uid):
    with SessionLocal() as db:
        assert questions.spend_total(db, uid, date(2026, 11, 1), TODAY) == D("2100.00")


def test_spend_at_shop_last_week(uid):
    with SessionLocal() as db:
        assert questions.spend_total(db, uid, date(2026, 11, 9), date(2026, 11, 15), shop="City Mart") == D("1200.00")


def test_by_category(uid):
    with SessionLocal() as db:
        assert questions.by_category(db, uid, date(2026, 11, 1), TODAY) == [("food", D("1700.00")), ("health", D("400.00"))]


def test_compare_months(uid):
    with SessionLocal() as db:
        f = questions.answer(db, uid, Parsed(intent="ask_compare_last_month"), TODAY)
    assert f == {"question": "compare_last_month", "this_month_so_far": "2,100", "last_month": "3,500",
                 "difference": "1,400", "this_month_is": "less"}


def test_forecast_average_of_last_three_months(uid):
    with SessionLocal() as db:
        f = questions.forecast(db, uid, "food", TODAY)
    assert f == {"enough_data": True, "last_three_months": ["3,000", "3,000", "3,000"], "estimate": "3,000"}


def test_forecast_says_when_data_is_short(guest):
    add(guest, "100", "food", "2026-11-02T10:00:00")
    with SessionLocal() as db:
        f = questions.forecast(db, uid_of(guest), "food", TODAY)
    assert f == {"enough_data": False, "entries_since": "2026-11-02"}


def test_answer_spend_total_matches_shop_loosely(uid):
    p = Parsed(intent="ask_spend_total", shop="city mart", date_from="2026-11-09", date_to="2026-11-15")
    with SessionLocal() as db:
        f = questions.answer(db, uid, p, TODAY)
    assert (f["question"], f["shop"], f["total"]) == ("spend_total", "City Mart", "1,200")


def test_answer_top_category(uid):
    with SessionLocal() as db:
        f = questions.answer(db, uid, Parsed(intent="ask_top_category"), TODAY)
    assert f["top"][0] == {"category": "food", "amount": "1,700", "percent": 81}
    assert f["total"] == "2,100"


def test_answer_owe(uid):
    with SessionLocal() as db:
        f = questions.answer(db, uid, Parsed(intent="ask_owe"), TODAY)
    assert f["people"] == [{"name": "Ravi", "owes_you": "500"}]


def test_home_sentence(guest):
    assert guest.get("/api/home").json()["sentence"] == "You have not spent anything this month."
    guest.post("/api/expenses", json={"amount": "250", "category": "food"})
    home = guest.get("/api/home").json()
    assert home["sentence"] == "This month you spent 250 rupees."
    assert len(home["recent"]) == 1 and home["reminder"] is None
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest tests/test_questions.py -q`
Expected: failures with `AttributeError: module 'questions' has no attribute 'spend_total'`.

- [ ] **Step 3: Add to `questions.py`**

Replace the import block at the top with:
```python
from datetime import date, datetime, time
from decimal import Decimal

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import money
import templates
from models import Expense, Person, Settlement
```

Append:
```python
def month_start(d: date) -> date:
    return d.replace(day=1)


def add_months(d: date, n: int) -> date:
    years, month0 = divmod(d.month - 1 + n, 12)
    return date(d.year + years, month0 + 1, 1)


def _iso_or(value: str | None, default: date) -> date:
    try:
        return date.fromisoformat(value) if value else default
    except ValueError:
        return default


def spend_total(db: Session, uid: int, d_from: date, d_to: date, category: str | None = None,
                shop: str | None = None) -> Decimal:
    q = select(func.coalesce(func.sum(Expense.my_share), 0)).where(
        Expense.user_id == uid, Expense.spent_at.between(*day_range(d_from, d_to)))
    if category:
        q = q.where(Expense.category == category)
    if shop:
        q = q.where(Expense.shop == shop)
    return Decimal(db.scalar(q)).quantize(money.CENT)


def by_category(db: Session, uid: int, d_from: date, d_to: date) -> list[tuple[str, Decimal]]:
    total = func.sum(Expense.my_share)
    rows = db.execute(select(Expense.category, total)
                      .where(Expense.user_id == uid, Expense.spent_at.between(*day_range(d_from, d_to)))
                      .group_by(Expense.category).order_by(total.desc())).all()
    return [(c, Decimal(s).quantize(money.CENT)) for c, s in rows if s and s > 0]


def forecast(db: Session, uid: int, category: str, today: date) -> dict:
    """Next month = average of the last three full months for this category (pandas)."""
    window = add_months(month_start(today), -3)
    first = db.scalar(select(func.min(Expense.spent_at)).where(Expense.user_id == uid))
    if first is None or first.date() >= add_months(window, 1):
        return {"enough_data": False, "entries_since": first.date().isoformat() if first else None}
    rows = db.execute(select(Expense.spent_at, Expense.my_share).where(
        Expense.user_id == uid, Expense.category == category,
        Expense.spent_at >= datetime.combine(window, time.min),
        Expense.spent_at < datetime.combine(month_start(today), time.min))).all()
    df = pd.DataFrame(rows, columns=["spent_at", "my_share"])
    df["month"] = pd.to_datetime(df["spent_at"]).dt.to_period("M")
    sums = df.groupby("month")["my_share"].sum()
    months = [pd.Period(add_months(window, i), freq="M") for i in range(3)]
    totals = [Decimal(str(sums.get(m, 0))).quantize(money.CENT) for m in months]
    estimate = (sum(totals) / 3).quantize(money.CENT)
    return {"enough_data": True, "last_three_months": [templates.format_inr(x) for x in totals],
            "estimate": templates.format_inr(estimate)}


def match_shop(db: Session, uid: int, shop: str | None) -> str | None:
    if not shop:
        return None
    shops = list(db.scalars(select(Expense.shop).where(Expense.user_id == uid, Expense.shop.is_not(None)).distinct()))
    kind, value = money.match_name(shop, shops)
    return value[0] if kind == "ambiguous" else value


def answer(db: Session, uid: int, p, today: date) -> dict:
    """Facts for one question intent. Claude only turns these into a sentence."""
    d_from = _iso_or(p.date_from, month_start(today))
    d_to = _iso_or(p.date_to, today)
    period = {"from": d_from.isoformat(), "to": d_to.isoformat()}
    fmt = templates.format_inr
    if p.intent == "ask_top_category":
        rows = by_category(db, uid, d_from, d_to)
        total = sum((a for _, a in rows), Decimal("0"))
        return {"question": "top_category", **period, "total": fmt(total),
                "top": [{"category": c, "amount": fmt(a), "percent": round(a * 100 / total)} for c, a in rows[:3]]}
    if p.intent == "ask_compare_last_month":
        this_start = month_start(today)
        last_start = add_months(this_start, -1)
        this = spend_total(db, uid, this_start, today)
        last = spend_total(db, uid, last_start, date.fromordinal(this_start.toordinal() - 1))
        return {"question": "compare_last_month", "this_month_so_far": fmt(this), "last_month": fmt(last),
                "difference": fmt(abs(this - last)),
                "this_month_is": "more" if this > last else "less" if this < last else "same"}
    if p.intent == "ask_forecast":
        category = p.category or "food"
        return {"question": "forecast_next_month", "category": category, **forecast(db, uid, category, today)}
    if p.intent == "ask_owe":
        rows = [b for b in balances(db, uid) if b["balance"] != 0]
        if p.person:
            kind, value = money.match_name(p.person, [b["name"] for b in rows])
            wanted = value if kind == "ambiguous" else [value]
            rows = [b for b in rows if b["name"] in wanted]
        return {"question": "owe", "people": [
            {"name": b["name"], ("owes_you" if b["balance"] > 0 else "you_owe"): fmt(abs(b["balance"]))} for b in rows]}
    shop = match_shop(db, uid, p.shop)
    return {"question": "spend_total", **period, "category": p.category, "shop": shop,
            "total": fmt(spend_total(db, uid, d_from, d_to, p.category, shop))}
```

- [ ] **Step 4: Add `/api/home` to `main.py`**

Add `import templates` to the imports. Then append:
```python
@app.get("/api/home")
def home(user: User = Depends(current_user), db: Session = Depends(get_db)):
    today = date.today()
    total = questions.spend_total(db, user.id, questions.month_start(today), today)
    return {"sentence": templates.month_sentence(total, user.language), "month_total": str(total),
            "recent": questions.history(db, user.id, limit=3), "reminder": None}
```

- [ ] **Step 5: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `51 passed`.

- [ ] **Step 6: Checkpoint (no commit)**

---

### Task 6: Speech, Claude, and the voice endpoints (`speech.py`, `understand.py` part 2, `/api/voice`, `/api/draft`, `/api/tts`)

**Files:**
- Create: `project_build/backend/speech.py`
- Modify: `project_build/backend/understand.py` (append the real Claude calls and the English answer writer)
- Modify: `project_build/backend/main.py` (voice routes)
- Test: `project_build/backend/tests/test_voice.py`

**Interfaces:**
- Consumes: `dialog.*`, `templates.*`, `questions.answer`, `understand.Parsed`, `understand.stub_parse`, `db.STUB_AI`, `db.SARVAM_API_KEY`, `db.GOOGLE_API_KEY`
- Produces:
  - `speech.transcribe(audio: bytes, mime: str, language: str) -> str | None`. Stub mode decodes the bytes as typed text.
  - `speech.speak(text, language, rate=0.85) -> tuple[b64 | None, mime | None]`. Stub mode returns `(None, None)`.
  - `understand.parse(transcript, people, today, expect="anything", draft=None) -> Parsed`. On any failure it returns `intent="unknown"`.
  - `understand.english_answer(facts) -> str`
  - `understand.write_answer(question, facts, lang) -> str`
  - `POST /api/voice` (multipart: `audio` file, `draft` JSON string, `expect`) returns `{transcript, intent, draft, expect, choices, missing, big_check_text, next, reply_text, reply_audio, reply_mime}`. `next` is one of `confirm | ask | choose_person | answer | save | form | undo | repeat | retry`.
  - `POST /api/draft {draft}`: same response shape, no audio input (used after tapping a person choice)
  - `POST /api/tts {text, language} -> {"audio": b64 | None, "mime": str | None}`

- [ ] **Step 1: Write the failing tests**

`project_build/backend/tests/test_voice.py`:
```python
import json


def say(c, text, expect="anything", draft=None):
    r = c.post("/api/voice", files={"audio": ("typed.txt", text.encode(), "text/plain")},
               data={"expect": expect, "draft": json.dumps(draft or {})})
    assert r.status_code == 200, r.text
    return r.json()


def test_simple_expense_is_read_back(guest):
    r = say(guest, "I paid 1,200 rupees for groceries at City Mart")
    assert r["next"] == "confirm" and r["expect"] == "yes_no"
    assert r["reply_text"] == "You paid 1,200 rupees for groceries at City Mart. Shall I save it?"
    assert r["draft"]["amount"] == "1200.00" and r["draft"]["shop"] == "City Mart"
    assert r["big_check_text"] is None and r["reply_audio"] is None
    assert guest.get("/api/history").json() == []  # voice never saves by itself


def test_yes_saves_and_no_opens_form(guest):
    r = say(guest, "I paid 200 for milk")
    assert say(guest, "yes", "yes_no", r["draft"])["next"] == "save"
    assert say(guest, "haan", "yes_no", r["draft"])["next"] == "save"
    assert say(guest, "no", "yes_no", r["draft"])["next"] == "form"


def test_missing_amount_is_asked_then_filled(guest):
    r = say(guest, "I bought groceries")
    assert (r["next"], r["expect"], r["reply_text"]) == ("ask", "amount", "How much was it?")
    r2 = say(guest, "500", "amount", r["draft"])
    assert r2["next"] == "confirm" and r2["draft"]["amount"] == "500.00" and r2["draft"]["category"] == "food"


def test_close_names_ask_which_person(guest):
    guest.post("/api/people", json={"name": "Ravi"})
    guest.post("/api/people", json={"name": "Ravindra"})
    r = say(guest, "I paid 300 for lunch with Ravin")
    assert (r["next"], r["choices"], r["reply_text"]) == ("choose_person", ["Ravi", "Ravindra"], "Did you mean Ravi or Ravindra?")
    tapped = guest.post("/api/draft", json={"draft": {**r["draft"], "person": "Ravindra", "person_ok": True}}).json()
    assert tapped["reply_text"] == "You paid 300 rupees for lunch. Ravindra owes you 150 rupees. Shall I save it?"
    spoken = say(guest, "Ravindra", "person", r["draft"])
    assert spoken["next"] == "confirm" and spoken["draft"]["person"] == "Ravindra"


def test_big_amount_has_second_check(guest):
    r = say(guest, "I paid 15000 for rent")
    assert r["big_check_text"] == "That is 15,000 rupees. Is that right?" and r["draft"]["category"] == "bills"


def test_question_is_answered_from_database(guest):
    guest.post("/api/expenses", json={"amount": "250", "category": "food"})
    r = say(guest, "How much did I spend this month?")
    assert r["next"] == "answer" and "250 rupees" in r["reply_text"]


def test_undo_and_repeat(guest):
    assert say(guest, "undo")["next"] == "undo"
    assert say(guest, "say that again")["next"] == "repeat"


def test_nothing_heard_and_not_understood(guest):
    assert say(guest, "")["reply_text"] == "Sorry, I could not hear that. Please try again."
    r = say(guest, "blah blah")
    assert (r["next"], r["reply_text"]) == ("retry", "Sorry, I did not understand. Please say it again.")


def test_settlement_by_voice(guest):
    guest.post("/api/people", json={"name": "Ravi"})
    r = say(guest, "Ravi paid me back 200")
    assert r["reply_text"] == "Ravi paid you back 200 rupees. Shall I save it?"
    assert r["draft"]["kind"] == "settlement"


def test_tts_stub_returns_no_audio(guest):
    assert guest.post("/api/tts", json={"text": "hello", "language": "en-IN"}).json() == {"audio": None, "mime": None}


def test_hindi_user_gets_hindi_reply(make_guest):
    g = make_guest("hi-IN")
    assert "1,200 रुपये" in say(g, "I paid 1,200 rupees for groceries at City Mart")["reply_text"]
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest tests/test_voice.py -q`
Expected: 11 failures with `404 Not Found` (the routes don't exist yet).

- [ ] **Step 3: Write `speech.py`**

```python
"""Speech-to-text and text-to-speech: Sarvam first, Google as fallback, or a no-network stub."""
import base64
import logging

import httpx

from db import GOOGLE_API_KEY, SARVAM_API_KEY, STUB_AI

log = logging.getLogger("speech")
TIMEOUT = 8.0
SARVAM_SPEAKER = "priya"  # bulbul:v3 speaker; all v3 speakers accept all five app languages


def transcribe(audio: bytes, mime: str, language: str) -> str | None:
    if STUB_AI:
        # ponytail: in stub mode the "audio" is typed text from the frontend's stub-mode text box
        return audio.decode("utf-8", "ignore").strip() or None
    if not audio:
        return None
    for name, fn in (("sarvam", _sarvam_stt), ("google", _google_stt)):
        try:
            text = fn(audio, mime, language)
            if text and text.strip():
                return text.strip()
        except Exception:
            log.exception("%s speech-to-text failed", name)
    return None


def _sarvam_stt(audio: bytes, mime: str, language: str) -> str | None:
    r = httpx.post("https://api.sarvam.ai/speech-to-text",
                   headers={"api-subscription-key": SARVAM_API_KEY},
                   files={"file": ("speech.webm", audio, mime.split(";")[0])},
                   data={"model": "saaras:v4", "mode": "codemix", "language_code": language},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("transcript")


def _google_stt(audio: bytes, mime: str, language: str) -> str | None:
    if not GOOGLE_API_KEY:
        return None
    r = httpx.post("https://speech.googleapis.com/v1/speech:recognize", params={"key": GOOGLE_API_KEY},
                   json={"config": {"encoding": "WEBM_OPUS", "sampleRateHertz": 48000, "languageCode": language},
                         "audio": {"content": base64.b64encode(audio).decode()}},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return " ".join(res["alternatives"][0]["transcript"] for res in r.json().get("results", []))


def speak(text: str, language: str, rate: float = 0.85) -> tuple[str | None, str | None]:
    if STUB_AI or not text:
        return None, None
    text = text[:2500]
    for name, fn in (("sarvam", _sarvam_tts), ("google", _google_tts)):
        try:
            audio, mime = fn(text, language, rate)
            if audio:
                return audio, mime
        except Exception:
            log.exception("%s text-to-speech failed", name)
    return None, None


def _sarvam_tts(text: str, language: str, rate: float):
    r = httpx.post("https://api.sarvam.ai/text-to-speech",
                   headers={"api-subscription-key": SARVAM_API_KEY},
                   json={"text": text, "language_code": language, "model": "bulbul:v3",
                         "speaker": SARVAM_SPEAKER, "pace": max(0.5, min(2.0, rate))},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["audios"][0], "audio/wav"


def _google_tts(text: str, language: str, rate: float):
    if not GOOGLE_API_KEY:
        return None, None
    r = httpx.post("https://texttospeech.googleapis.com/v1/text:synthesize", params={"key": GOOGLE_API_KEY},
                   json={"input": {"text": text}, "voice": {"languageCode": language},
                         "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate}},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["audioContent"], "audio/mpeg"
```

- [ ] **Step 4: Append the Claude calls to `understand.py`**

Add `import json` and `import logging` to the imports, plus `from db import STUB_AI`. Then append:
```python
log = logging.getLogger("understand")
MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
LANG_NAMES = {"en-IN": "English", "hi-IN": "Hindi", "te-IN": "Telugu", "ta-IN": "Tamil", "ml-IN": "Malayalam"}

PARSE_SYSTEM = """You turn one spoken sentence from a money-tracking app into JSON. Users are in India and speak English, Hindi, Telugu, Tamil or Malayalam, often mixed (for example "Ravi ne 500 diye for sabzi"), sometimes with regional dialect.

Intents:
- add_expense: the user spent money ("I paid 1200 for groceries at City Mart").
- add_settlement: money paid back between the user and a person. "Ravi paid me back 200" is they_paid_me; "I gave Ravi 200 back" is i_paid_them.
- ask_spend_total: how much was spent, optionally on a category, at a shop, or in a period.
- ask_top_category: what they spent the most on.
- ask_compare_last_month: whether they spent more or less than last month.
- ask_forecast: what they will spend next month; set category.
- ask_owe: how much they owe, or how much someone owes them.
- confirm_yes, confirm_no, undo, repeat ("say that again"), help ("what can I say").
- unknown: anything else. Return unknown rather than guessing.

Fields (null when not said):
- amount: a number. Words count: "five hundred" = 500, "paanch sau" = 500, "twelve fifty" = 1250, "2 thousand" = 2000, "1.5 lakh" = 150000.
- item: the thing bought, a few words, as the user said it.
- category: food (groceries, vegetables, sabzi, milk, restaurant), travel (auto, bus, train, taxi, petrol), bills (electricity, phone, gas, water, rent), health (medicine, doctor, hospital, tests), shopping (clothes, household things), other.
- shop: the shop or place name.
- person: the other person's name as spoken; if it is clearly one of the saved people, use that spelling.
- paid_by: "me" if the user paid, "them" if the other person paid.
- split: "equal" when shared with a person ("with Ravi"), "full" when the side that did not pay owes all of it ("he owes all of it", "I paid for Ravi's medicine"), "none" when there is no person.
- direction: for add_settlement only.
- date_from, date_to: ISO dates for questions about a period, worked out from today's date ("last week" is Monday to Sunday of the previous week).
If the app just asked for one detail ("Asked for"), a short reply such as "500" or "Ravi" fills that detail; use the draft's intent (add_expense or add_settlement)."""

ANSWER_SYSTEM = """You answer a money question for an app used by older people and people with little schooling in India.
Write one or two short, plain sentences in {language}, in that language's own script. Use only the facts given; never calculate or invent a number. Write each amount as the digits given, followed by the word for rupees in {language}; never use the ₹ sign. Name categories in everyday words. If enough_data is false, kindly say you need three months of entries to make an estimate. If there is nothing to report, say so plainly."""


def _opt(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


def _enum(values) -> dict:
    return {"type": "string", "enum": list(values)}


_FIELDS = ["intent", "amount", "item", "category", "shop", "person", "paid_by", "split", "direction",
           "date_from", "date_to"]
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": _FIELDS,
    "properties": {
        "intent": _enum(INTENTS),
        "amount": _opt({"type": "number"}),
        "item": _opt({"type": "string"}),
        "category": _opt(_enum(CATEGORIES)),
        "shop": _opt({"type": "string"}),
        "person": _opt({"type": "string"}),
        "paid_by": _opt(_enum(("me", "them"))),
        "split": _opt(_enum(("none", "equal", "full"))),
        "direction": _opt(_enum(("they_paid_me", "i_paid_them"))),
        "date_from": _opt({"type": "string", "format": "date"}),
        "date_to": _opt({"type": "string", "format": "date"}),
    },
}

_client = None


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic(timeout=20.0, max_retries=1)  # reads ANTHROPIC_API_KEY
    return _client


def parse(transcript: str, people: list[str], today: date, expect: str = "anything", draft: dict | None = None) -> Parsed:
    if STUB_AI:
        return stub_parse(transcript, people, today)
    context = (f"Today: {today.isoformat()} ({today.strftime('%A')}). Saved people: {', '.join(people) or 'none'}.\n"
               f"Draft so far: {json.dumps(draft or {}, ensure_ascii=False)}. Asked for: {expect}.\n"
               f"Sentence: {transcript}")
    try:
        resp = client().beta.messages.create(
            model=MODEL, max_tokens=2000, betas=[FALLBACK_BETA], fallbacks="default",
            system=PARSE_SYSTEM, messages=[{"role": "user", "content": context}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}})
        if resp.stop_reason == "refusal":
            return Parsed(intent="unknown")
        text = next(b.text for b in resp.content if b.type == "text")
        return Parsed.model_validate_json(text)
    except Exception:
        log.exception("Claude parse failed")
        return Parsed(intent="unknown")


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b')}"


def english_answer(f: dict) -> str:
    """Plain English answer from the facts: used in stub mode and when Claude is unavailable."""
    q = f.get("question")
    if q == "spend_total":
        what = f" on {f['category']}" if f.get("category") else ""
        where = f" at {f['shop']}" if f.get("shop") else ""
        return f"You spent {f['total']} rupees{what}{where} between {_day(f['from'])} and {_day(f['to'])}."
    if q == "top_category":
        if not f["top"]:
            return "You have not spent anything in that time."
        top = f["top"][0]
        return f"Most of your money went on {top['category']}: {top['amount']} rupees out of {f['total']} rupees."
    if q == "compare_last_month":
        if f["this_month_is"] == "same":
            return f"You have spent {f['this_month_so_far']} rupees this month, the same as last month."
        return (f"So far this month you have spent {f['this_month_so_far']} rupees. Last month you spent "
                f"{f['last_month']} rupees. That is {f['difference']} rupees {f['this_month_is']}.")
    if q == "forecast_next_month":
        if not f["enough_data"]:
            return "I need three months of entries before I can estimate that."
        return f"Next month you will probably spend about {f['estimate']} rupees on {f['category']}."
    if q == "owe":
        if not f["people"]:
            return "Everyone is settled up."
        parts = [f"{p['name']} owes you {p['owes_you']} rupees" if "owes_you" in p
                 else f"You owe {p['name']} {p['you_owe']} rupees" for p in f["people"][:3]]
        return ". ".join(parts) + "."
    return "Sorry, I did not understand."


def write_answer(question: str, facts: dict, lang: str) -> str:
    fallback = english_answer(facts)
    if STUB_AI:
        return fallback
    try:
        resp = client().beta.messages.create(
            model=MODEL, max_tokens=2000, betas=[FALLBACK_BETA], fallbacks="default",
            system=ANSWER_SYSTEM.format(language=LANG_NAMES[lang]),
            messages=[{"role": "user", "content": f"Question: {question}\nFacts: {json.dumps(facts, ensure_ascii=False)}"}],
            output_config={"effort": "low"})
        text = " ".join(b.text for b in resp.content if b.type == "text").strip()
        return text if text and resp.stop_reason != "refusal" else fallback
    except Exception:
        log.exception("Claude answer failed")
        return fallback
```

- [ ] **Step 5: Add the voice routes to `main.py`**

Change the FastAPI import line to `from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile`. Add `import json`, `import dialog`, `import speech` and `import understand`. Then append:
```python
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
        intent = {"yes": "confirm_yes", "no": "confirm_no"}.get(yn) or understand.parse(transcript, people, today, expect, d).intent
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
    if p.intent == "help":
        return turn(user, "answer", templates.t("help", lang), **said)
    if p.intent.startswith("ask_"):
        facts = questions.answer(db, user.id, p, today)
        return turn(user, "answer", understand.write_answer(transcript, facts, lang), **said)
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


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language: Lang


@app.post("/api/tts")
@limiter.limit(cfg.RATE_LIMIT)
def tts(request: Request, body: TtsIn, user: User = Depends(current_user)):
    audio, mime = speech.speak(body.text, body.language, user.speech_rate)
    return {"audio": audio, "mime": mime}
```

- [ ] **Step 6: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `62 passed`.

- [ ] **Step 7: Checkpoint (no commit)**

---

### Task 7: Reminders and the family read-only link

**Files:**
- Modify: `project_build/backend/main.py` (reminder in `/api/home`; helper-link and shared routes)
- Test: `project_build/backend/tests/test_family.py`

**Interfaces:**
- Consumes: `questions.balances`, `questions.history`, `questions.spend_total`, `templates.reminder`, `templates.month_sentence`, `main.people_out`
- Produces:
  - `main.reminder_text(db, user, today) -> str | None`. It sets `reminder_last_shown`, so the reminder shows once per month.
  - routes:
    - `GET /api/helper-link -> {"token": str | None}`
    - `POST /api/helper-link -> {"token"}` (revokes older links)
    - `DELETE /api/helper-link` (204)
    - `GET /api/shared/{token} -> {"name", "language", "sentence", "people", "history"}`, no login, 404 once revoked

- [ ] **Step 1: Write the failing tests**

`project_build/backend/tests/test_family.py`:
```python
from datetime import date

import pytest

import templates


def owe_ravi_450(g):
    g.post("/api/expenses", json={"amount": "900", "category": "food", "person_name": "Ravi",
                                  "paid_by": "them", "split": "equal"})


def test_reminder_shows_once_a_month(guest):
    guest.put("/api/settings", json={"reminder_day": 1})
    owe_ravi_450(guest)
    first = guest.get("/api/home").json()["reminder"]
    assert first == f"It is the {templates.ordinal(date.today().day)}. You owe Ravi 450 rupees."
    assert guest.get("/api/home").json()["reminder"] is None


def test_no_reminder_when_nothing_owed(guest):
    guest.put("/api/settings", json={"reminder_day": 1})
    assert guest.get("/api/home").json()["reminder"] is None


def test_no_reminder_before_the_day(guest):
    if date.today().day >= 28:
        pytest.skip("needs a date before the 28th")
    guest.put("/api/settings", json={"reminder_day": 28})
    owe_ravi_450(guest)
    assert guest.get("/api/home").json()["reminder"] is None


def test_family_link_is_read_only_and_revocable(guest, client):
    owe_ravi_450(guest)
    assert guest.get("/api/helper-link").json() == {"token": None}
    token = guest.post("/api/helper-link").json()["token"]
    shared = client.get(f"/api/shared/{token}")
    assert shared.status_code == 200
    body = shared.json()
    assert body["people"][0]["name"] == "Ravi" and len(body["history"]) == 1 and body["language"] == "en-IN"
    assert client.post(f"/api/shared/{token}").status_code == 405
    assert guest.delete("/api/helper-link").status_code == 204
    assert client.get(f"/api/shared/{token}").status_code == 404
    assert guest.get("/api/helper-link").json() == {"token": None}


def test_new_link_replaces_old(guest, client):
    old = guest.post("/api/helper-link").json()["token"]
    new = guest.post("/api/helper-link").json()["token"]
    assert client.get(f"/api/shared/{old}").status_code == 404
    assert client.get(f"/api/shared/{new}").status_code == 200
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest tests/test_family.py -q`
Expected: failures. The reminder is `None` instead of the sentence, and the helper-link routes return 404.

- [ ] **Step 3: Edit `main.py`**

Change the SQLAlchemy import to `from sqlalchemy import select, update` and the models import to `from models import Expense, HelperLink, Person, Settlement, User`.

Replace the `home` route with:
```python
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
```

Append:
```python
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
```

- [ ] **Step 4: Run the tests to make sure they pass**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q`
Expected: `67 passed` (66 passed plus 1 skipped on the 28th–31st of a month).

- [ ] **Step 5: Checkpoint (no commit)**

---

### Task 8: Seed data

**Files:**
- Create: `project_build/backend/seed.py`

**Interfaces:**
- Consumes: `models.*`, `money.my_share`, `questions.balances`, `questions.spend_total`, `questions.add_months`, `questions.month_start`, `main.hash_token`
- Produces: a demo user in the main database with 3+ months of entries and Ravi / Meena / Arjun. It prints the URL `http://localhost:5173/#token=...`.

- [ ] **Step 1: Write `seed.py`**

```python
"""Fill the MAIN database with three months of realistic demo data.
Run from project_build/backend:  .venv\\Scripts\\python seed.py"""
import random
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

import money
import questions
from db import SessionLocal
from main import hash_token  # importing main also creates the tables
from models import Expense, Person, Settlement, User


def seed() -> None:
    rng = random.Random(42)
    today = date.today()
    start = questions.add_months(questions.month_start(today), -3)
    token = secrets.token_urlsafe(32)
    with SessionLocal() as db:
        user = User(token_hash=hash_token(token), name="Demo", language="en-IN", reminder_day=1)
        db.add(user)
        db.flush()
        people = {n: Person(user_id=user.id, name=n) for n in ("Ravi", "Meena", "Arjun")}
        db.add_all(people.values())
        db.flush()

        def add(day, amount, category, item, shop=None, person=None, paid_by="me", split="none", hour=10):
            amount = Decimal(amount).quantize(money.CENT)
            split = split if person else "none"
            db.add(Expense(user_id=user.id, amount=amount,
                           my_share=money.my_share(amount, person is not None, paid_by, split),
                           category=category, item=item, shop=shop,
                           person_id=people[person].id if person else None,
                           paid_by=paid_by if person else "me", split=split,
                           spent_at=datetime(day.year, day.month, day.day, hour, rng.randint(0, 59)),
                           input_method="voice"))

        day = start
        while day <= today:
            if day.weekday() == 5:
                add(day, rng.randint(800, 1500), "food", "groceries", "City Mart", hour=11)
            if day.weekday() in (1, 4):
                add(day, rng.randint(100, 400), "food", "vegetables", "Lakshmi Kirana", hour=9)
            if day.weekday() in (0, 2, 3):
                add(day, rng.choice([40, 60, 80, 120]), "travel", "auto", hour=8)
            if day.weekday() == 6:
                add(day, rng.choice([20, 30, 40]), "travel", "bus", hour=17)
            if day.day == 5:
                add(day, rng.randint(1200, 1800), "bills", "electricity bill")
                add(day, 299, "bills", "phone recharge")
            if day.day in (8, 22):
                add(day, rng.randint(200, 600), "health", "medicines", "Apollo Pharmacy", hour=18)
            if day.day == 15:
                add(day, rng.randint(500, 2500), "shopping", "clothes", "Big Bazaar", hour=16)
            day += timedelta(days=1)

        # Open balances for the demo: you owe Ravi 450, Meena owes you 250, Arjun is settled up.
        recent = today - timedelta(days=3)
        add(recent, 900, "food", "groceries", "City Mart", person="Ravi", paid_by="them", split="equal")
        add(recent, 500, "food", "vegetables", person="Meena", split="equal")
        add(recent - timedelta(days=10), 1200, "health", "medicine", person="Arjun", split="full")
        db.add(Settlement(user_id=user.id, person_id=people["Arjun"].id, amount=Decimal("1200.00"),
                          direction="they_paid_me", settled_at=datetime(recent.year, recent.month, recent.day, 19),
                          input_method="voice"))
        db.commit()
        print("Balances:", [(b["name"], str(b["balance"])) for b in questions.balances(db, user.id)])
        print("This month:", questions.spend_total(db, user.id, questions.month_start(today), today))
    print(f"\nOpen http://localhost:5173/#token={token}")


if __name__ == "__main__":
    seed()
```

- [ ] **Step 2: Run it and check the output**

Run: `cd $PB\backend; .venv\Scripts\python seed.py`
Expected:
```
Balances: [('Arjun', '0.00'), ('Meena', '250.00'), ('Ravi', '-450.00')]
This month: <a positive amount>
Open http://localhost:5173/#token=<token>
```
Save the printed URL for Task 13.

- [ ] **Step 3: Checkpoint (no commit)**

---

### Task 9: Frontend foundation (Vite project, API helper, words in 5 languages, formatting, styles)

**Files:**
- Create: `project_build/frontend/package.json`, `vite.config.js`, `index.html`
- Create: `project_build/frontend/src/api.js`, `text.js`, `format.js`, `check.js`, `Entry.jsx`, `styles.css`

**Interfaces:**
- Produces:
  - `api(path, {method, body, form}) -> Promise<json | null>`. It throws an `Error` with `.status` when the server answers with an error; a network failure has no `.status`.
  - `token()`, `ensureGuest(language)`
  - `saveEntry(kind: 'expenses' | 'settlements', entry) -> {saved: row} | {queued: true}`. It stamps `spent_at` / `settled_at` with the current time and queues the entry only when the network is down.
  - `flushQueue()`, `play({b64, mime} | null) -> Promise`, `speak(text, language)`
  - `text.js`: `LANGS` ([code, name in own script]), `STRINGS` ({en, hi, te, ta, ml}), `t(lang, key, vars)`
  - `format.js`: `formatInr(amount) -> '₹1,00,000'`, `formatDay(iso, lang) -> 'Tuesday, 24 Nov'`
  - `Entry.jsx`: default `Entry({e, lang, children})`, `CAT_ICON`, `balanceLabel(balance, lang) -> [icon, label, cssClass]`

- [ ] **Step 1: Create the project and install packages**

`project_build/frontend/package.json`:
```json
{
  "name": "voice-money",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "check": "node src/check.js"
  }
}
```

Run:
```powershell
cd $PB\frontend
npm install react react-dom
npm install -D vite @vitejs/plugin-react
```
Expected: both finish with `added N packages`, no errors.

`project_build/frontend/vite.config.js`:
```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The backend runs on :8000; the proxy keeps everything same-origin, so no CORS is needed.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
```

`project_build/frontend/index.html`:
```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <meta name="theme-color" content="#0b5d1e" />
    <title>Money by voice</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

- [ ] **Step 2: Write the failing check script**

`project_build/frontend/src/check.js`:
```js
// Plain-assert checks for the two pure modules. Run: npm run check
import assert from 'node:assert/strict'
import { formatDay, formatInr } from './format.js'
import { STRINGS } from './text.js'

assert.equal(formatInr(100000), '₹1,00,000')
assert.equal(formatInr('1200.00'), '₹1,200')
assert.equal(formatInr('1250.50'), '₹1,250.50')
assert.equal(formatDay('2026-11-24T10:00:00', 'en-IN'), 'Tuesday, 24 Nov')
const keys = Object.keys(STRINGS.en).sort()
for (const [lang, strings] of Object.entries(STRINGS)) {
  assert.deepEqual(Object.keys(strings).sort(), keys, `text.js: ${lang} keys differ from en`)
}
console.log('format and text checks passed')
```

Run: `cd $PB\frontend; npm run check`
Expected: fails with `Cannot find module ... format.js`.

- [ ] **Step 3: Write `format.js`**

```js
// Ported from SplitSync utils.js: Indian ₹ grouping and real dates (never "3d ago").
export function formatInr(amount) {
  const n = Number(amount)
  return '₹' + n.toLocaleString('en-IN', { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 })
}

export function formatDay(iso, lang = 'en-IN') {
  return new Date(iso).toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'short' })
}
```

- [ ] **Step 4: Write `text.js`**

The Hindi, Telugu, Tamil and Malayalam text needs a native speaker's check before the demo.

```js
// Every on-screen word, in the 5 app languages. t(lang, key, {name}) fills {name}-style slots.
export const LANGS = [['en-IN', 'English'], ['hi-IN', 'हिन्दी'], ['te-IN', 'తెలుగు'], ['ta-IN', 'தமிழ்'], ['ml-IN', 'മലയാളം']]

export const STRINGS = {
  en: {
    tab_home: 'Home', tab_people: 'People', tab_history: 'History', tab_settings: 'Settings',
    tap_talk: 'Tap and talk', try: 'Try:',
    examples: ['I paid 200 for milk', 'I paid 500 for groceries with Ravi', 'How much did I spend this month?', 'Ravi paid me back 200'],
    use_buttons: 'Use buttons instead', hear_it: 'Hear it',
    listening: "I'm listening…", thinking: 'One moment…', yes_save: 'YES, SAVE', no_change: 'NO, CHANGE IT',
    saved: 'Saved.', undo: 'UNDO', undone: 'Removed. Nothing was saved.', nothing_to_undo: 'There is nothing to undo.',
    say_again: 'Say that again', close: 'Close', cancel: 'Cancel', try_again: 'Try again',
    went_wrong: 'Something went wrong. Please try again.', could_not_save: 'Could not save. Try again.',
    could_not_load: 'Could not load. Check the internet.', offline: 'No internet. You can still use the buttons.',
    offline_saved: 'Saved on this phone, will send when online.', not_heard: 'Sorry, I could not hear that. Please try again.',
    type_instead: 'Type what you would say (test mode)', send: 'Send',
    choose_language: 'Choose your language', mic_title: 'Talk to the app',
    mic_explain: 'The app needs the microphone so you can talk to it. It does not keep your voice.',
    mic_allow: 'Allow microphone', mic_skip: 'Not now, use buttons',
    form_amount: 'How much was it?', enter_amount: 'Please enter an amount more than ₹0.', next: 'Next', change: 'Change',
    form_category: 'What was it for?', form_with: 'Was it with someone?', just_me: 'Just me',
    new_name: 'Someone new: type their name', form_who_paid: 'Who paid?', me: 'I paid', they_did: '{name} paid',
    form_split: 'How to share it?', split_equal: 'Half each', split_full_they: '{name} owes all of it', split_full_me: 'I owe all of it',
    check_title: 'Is this right?', big_check: 'That is {amount}. Is that right?', yes: 'Yes', no: 'No', save: 'Save',
    summary_amount: 'Amount', summary_for: 'For', summary_with: 'With', summary_paid_by: 'Paid by', summary_split: 'Shared',
    cat_food: 'Food', cat_travel: 'Travel', cat_bills: 'Bills', cat_health: 'Health', cat_shopping: 'Shopping', cat_other: 'Other',
    with_name: 'with {name}', paid_by_name: '{name} paid', paid_you_back: '{name} paid you back', you_paid_back: 'You paid {name} back',
    owes_you: 'owes you {amount}', you_owe: 'you owe {amount}', settled: 'settled up', paid_back: 'Paid back',
    they_paid_me: '{name} paid me', i_paid_them: 'I paid {name}',
    add_person: 'Add a person', add: 'Add', no_people: 'No people yet. Add someone you share money with.',
    history_empty: 'Nothing saved yet.', delete: 'Delete', delete_confirm: 'Delete this entry?', yes_delete: 'Yes, delete', keep_it: 'No, keep it',
    language: 'Language', speech_speed: 'Speaking speed', slower: 'Slower', normal: 'Normal', faster: 'Faster',
    text_size: 'Text size', large: 'Large', 'extra-large': 'Extra large', reminder: 'Monthly reminder', reminder_day: 'Day of the month', off: 'Off',
    family_link: 'Family helper', family_explain: 'Give one trusted family member a link to see your records. They cannot change anything.',
    create_link: 'Make a link', copy: 'Copy link', copied: 'Copied', share: 'Share', turn_off: 'Turn off the link',
    family_title: 'Money records (read only)', link_broken: 'This link is not working.',
  },
  hi: {
    tab_home: 'होम', tab_people: 'लोग', tab_history: 'हिसाब', tab_settings: 'सेटिंग',
    tap_talk: 'दबाएँ और बोलें', try: 'बोलकर देखें:',
    examples: ['मैंने दूध के लिए 200 दिए', 'मैंने रवि के साथ सब्ज़ी के लिए 500 दिए', 'इस महीने मैंने कितना खर्च किया?', 'रवि ने 200 वापस दिए'],
    use_buttons: 'बटन से भरें', hear_it: 'सुनें',
    listening: 'मैं सुन रहा हूँ…', thinking: 'एक पल…', yes_save: 'हाँ, सेव करें', no_change: 'नहीं, बदलें',
    saved: 'सेव हो गया।', undo: 'वापस लें', undone: 'हटा दिया। कुछ सेव नहीं हुआ।', nothing_to_undo: 'वापस लेने को कुछ नहीं है।',
    say_again: 'फिर से सुनाएँ', close: 'बंद करें', cancel: 'रद्द करें', try_again: 'फिर कोशिश करें',
    went_wrong: 'कुछ गड़बड़ हुई। फिर कोशिश करें।', could_not_save: 'सेव नहीं हुआ। फिर कोशिश करें।',
    could_not_load: 'खुल नहीं पाया। इंटरनेट देखें।', offline: 'इंटरनेट नहीं है। आप बटन से भर सकते हैं।',
    offline_saved: 'फ़ोन पर सेव है, इंटरनेट आने पर भेज देंगे।', not_heard: 'माफ़ कीजिए, मैं सुन नहीं पाया। फिर से बोलिए।',
    type_instead: 'जो बोलना है वह लिखें (टेस्ट)', send: 'भेजें',
    choose_language: 'अपनी भाषा चुनें', mic_title: 'ऐप से बात करें',
    mic_explain: 'ऐप से बात करने के लिए माइक्रोफ़ोन चाहिए। ऐप आपकी आवाज़ नहीं रखता।',
    mic_allow: 'माइक्रोफ़ोन चालू करें', mic_skip: 'अभी नहीं, बटन से',
    form_amount: 'कितने पैसे थे?', enter_amount: 'कृपया ₹0 से ज़्यादा रकम लिखें।', next: 'आगे', change: 'बदलें',
    form_category: 'किस चीज़ के लिए?', form_with: 'किसी के साथ था?', just_me: 'सिर्फ़ मैं',
    new_name: 'कोई नया: नाम लिखें', form_who_paid: 'पैसे किसने दिए?', me: 'मैंने दिए', they_did: '{name} ने दिए',
    form_split: 'कैसे बाँटें?', split_equal: 'आधा-आधा', split_full_they: 'पूरा {name} देंगे', split_full_me: 'पूरा मैं दूँगा',
    check_title: 'क्या यह सही है?', big_check: 'यह {amount} है। क्या यह सही है?', yes: 'हाँ', no: 'नहीं', save: 'सेव करें',
    summary_amount: 'रकम', summary_for: 'किसके लिए', summary_with: 'किसके साथ', summary_paid_by: 'किसने दिए', summary_split: 'बँटवारा',
    cat_food: 'खाना', cat_travel: 'सफ़र', cat_bills: 'बिल', cat_health: 'दवा-इलाज', cat_shopping: 'खरीदारी', cat_other: 'दूसरा',
    with_name: '{name} के साथ', paid_by_name: '{name} ने दिए', paid_you_back: '{name} ने वापस दिए', you_paid_back: 'आपने {name} को वापस दिए',
    owes_you: 'आपको {amount} देंगे', you_owe: 'आपको {amount} देने हैं', settled: 'हिसाब बराबर', paid_back: 'पैसे लौटाए',
    they_paid_me: '{name} ने मुझे दिए', i_paid_them: 'मैंने {name} को दिए',
    add_person: 'नया व्यक्ति जोड़ें', add: 'जोड़ें', no_people: 'अभी कोई नहीं। जिनके साथ पैसे बाँटते हैं उन्हें जोड़ें।',
    history_empty: 'अभी कुछ सेव नहीं है।', delete: 'हटाएँ', delete_confirm: 'क्या यह हटाना है?', yes_delete: 'हाँ, हटाएँ', keep_it: 'नहीं, रखें',
    language: 'भाषा', speech_speed: 'बोलने की रफ़्तार', slower: 'धीरे', normal: 'सामान्य', faster: 'तेज़',
    text_size: 'अक्षर का आकार', large: 'बड़ा', 'extra-large': 'बहुत बड़ा', reminder: 'महीने की याद', reminder_day: 'महीने की तारीख', off: 'बंद',
    family_link: 'परिवार की मदद', family_explain: 'परिवार के एक भरोसेमंद व्यक्ति को लिंक दें। वे सिर्फ़ देख सकते हैं, बदल नहीं सकते।',
    create_link: 'लिंक बनाएँ', copy: 'लिंक कॉपी करें', copied: 'कॉपी हो गया', share: 'भेजें', turn_off: 'लिंक बंद करें',
    family_title: 'पैसों का हिसाब (सिर्फ़ देखने के लिए)', link_broken: 'यह लिंक काम नहीं कर रहा।',
  },
  te: {
    tab_home: 'హోమ్', tab_people: 'వ్యక్తులు', tab_history: 'చరిత్ర', tab_settings: 'సెట్టింగ్‌లు',
    tap_talk: 'నొక్కి మాట్లాడండి', try: 'ఇలా చెప్పండి:',
    examples: ['పాల కోసం 200 చెల్లించాను', 'రవితో కలిసి కూరగాయలకు 500 చెల్లించాను', 'ఈ నెల ఎంత ఖర్చు చేశాను?', 'రవి 200 తిరిగి ఇచ్చాడు'],
    use_buttons: 'బటన్లతో నింపండి', hear_it: 'వినండి',
    listening: 'వింటున్నాను…', thinking: 'ఒక్క క్షణం…', yes_save: 'అవును, సేవ్ చేయి', no_change: 'వద్దు, మార్చు',
    saved: 'సేవ్ అయింది.', undo: 'వెనక్కి', undone: 'తీసేశాను. ఏమీ సేవ్ కాలేదు.', nothing_to_undo: 'వెనక్కి తీసుకోవడానికి ఏమీ లేదు.',
    say_again: 'మళ్ళీ చెప్పు', close: 'మూసివేయి', cancel: 'రద్దు', try_again: 'మళ్ళీ ప్రయత్నించండి',
    went_wrong: 'ఏదో తప్పు జరిగింది. మళ్ళీ ప్రయత్నించండి.', could_not_save: 'సేవ్ కాలేదు. మళ్ళీ ప్రయత్నించండి.',
    could_not_load: 'తెరవలేకపోయాం. ఇంటర్నెట్ చూడండి.', offline: 'ఇంటర్నెట్ లేదు. బటన్లతో నింపవచ్చు.',
    offline_saved: 'ఫోన్‌లో సేవ్ అయింది, ఇంటర్నెట్ వచ్చాక పంపుతాం.', not_heard: 'క్షమించండి, నాకు వినపడలేదు. మళ్ళీ చెప్పండి.',
    type_instead: 'చెప్పాలనుకున్నది టైప్ చేయండి (టెస్ట్)', send: 'పంపు',
    choose_language: 'మీ భాషను ఎంచుకోండి', mic_title: 'యాప్‌తో మాట్లాడండి',
    mic_explain: 'యాప్‌తో మాట్లాడటానికి మైక్రోఫోన్ కావాలి. యాప్ మీ గొంతును దాచుకోదు.',
    mic_allow: 'మైక్రోఫోన్ అనుమతించు', mic_skip: 'ఇప్పుడు కాదు, బటన్లు',
    form_amount: 'ఎంత అయింది?', enter_amount: 'దయచేసి ₹0 కంటే ఎక్కువ మొత్తం రాయండి.', next: 'తర్వాత', change: 'మార్చు',
    form_category: 'దేని కోసం?', form_with: 'ఎవరితోనైనా కలిసా?', just_me: 'నేను ఒక్కడినే',
    new_name: 'కొత్త వ్యక్తి: పేరు రాయండి', form_who_paid: 'ఎవరు చెల్లించారు?', me: 'నేను చెల్లించాను', they_did: '{name} చెల్లించారు',
    form_split: 'ఎలా పంచుకోవాలి?', split_equal: 'సగం సగం', split_full_they: 'మొత్తం {name} ఇవ్వాలి', split_full_me: 'మొత్తం నేను ఇవ్వాలి',
    check_title: 'ఇది సరైనదేనా?', big_check: 'ఇది {amount}. సరైనదేనా?', yes: 'అవును', no: 'కాదు', save: 'సేవ్ చేయి',
    summary_amount: 'మొత్తం', summary_for: 'దేని కోసం', summary_with: 'ఎవరితో', summary_paid_by: 'ఎవరు చెల్లించారు', summary_split: 'పంపకం',
    cat_food: 'ఆహారం', cat_travel: 'ప్రయాణం', cat_bills: 'బిల్లులు', cat_health: 'ఆరోగ్యం', cat_shopping: 'షాపింగ్', cat_other: 'ఇతరాలు',
    with_name: '{name} తో', paid_by_name: '{name} చెల్లించారు', paid_you_back: '{name} తిరిగి ఇచ్చారు', you_paid_back: 'మీరు {name} కి తిరిగి ఇచ్చారు',
    owes_you: 'మీకు {amount} ఇవ్వాలి', you_owe: 'మీరు {amount} ఇవ్వాలి', settled: 'లెక్క సరిపోయింది', paid_back: 'తిరిగి ఇచ్చారు',
    they_paid_me: '{name} నాకు ఇచ్చారు', i_paid_them: 'నేను {name} కి ఇచ్చాను',
    add_person: 'వ్యక్తిని చేర్చండి', add: 'చేర్చు', no_people: 'ఇంకా ఎవరూ లేరు. మీరు డబ్బు పంచుకునే వారిని చేర్చండి.',
    history_empty: 'ఇంకా ఏమీ సేవ్ కాలేదు.', delete: 'తొలగించు', delete_confirm: 'దీన్ని తొలగించాలా?', yes_delete: 'అవును, తొలగించు', keep_it: 'వద్దు, ఉంచు',
    language: 'భాష', speech_speed: 'మాట్లాడే వేగం', slower: 'నెమ్మదిగా', normal: 'సాధారణం', faster: 'వేగంగా',
    text_size: 'అక్షరాల పరిమాణం', large: 'పెద్దది', 'extra-large': 'చాలా పెద్దది', reminder: 'నెలవారీ గుర్తు', reminder_day: 'నెలలో తేదీ', off: 'ఆఫ్',
    family_link: 'కుటుంబ సహాయకుడు', family_explain: 'నమ్మకమైన కుటుంబ సభ్యునికి లింక్ ఇవ్వండి. వారు చూడగలరు, మార్చలేరు.',
    create_link: 'లింక్ తయారు చేయి', copy: 'లింక్ కాపీ', copied: 'కాపీ అయింది', share: 'పంచుకో', turn_off: 'లింక్ ఆపివేయి',
    family_title: 'డబ్బు లెక్కలు (చూడటానికి మాత్రమే)', link_broken: 'ఈ లింక్ పనిచేయడం లేదు.',
  },
  ta: {
    tab_home: 'முகப்பு', tab_people: 'நபர்கள்', tab_history: 'வரலாறு', tab_settings: 'அமைப்புகள்',
    tap_talk: 'தொட்டு பேசுங்கள்', try: 'இப்படி சொல்லுங்கள்:',
    examples: ['பாலுக்கு 200 கொடுத்தேன்', 'ரவியுடன் காய்கறிக்கு 500 கொடுத்தேன்', 'இந்த மாதம் எவ்வளவு செலவு செய்தேன்?', 'ரவி 200 திருப்பிக் கொடுத்தார்'],
    use_buttons: 'பொத்தான்களால் நிரப்பு', hear_it: 'கேளுங்கள்',
    listening: 'கேட்கிறேன்…', thinking: 'ஒரு நிமிடம்…', yes_save: 'ஆம், சேமி', no_change: 'இல்லை, மாற்று',
    saved: 'சேமிக்கப்பட்டது.', undo: 'திரும்பப் பெறு', undone: 'நீக்கப்பட்டது. எதுவும் சேமிக்கப்படவில்லை.', nothing_to_undo: 'திரும்பப் பெற எதுவும் இல்லை.',
    say_again: 'மீண்டும் சொல்', close: 'மூடு', cancel: 'ரத்து', try_again: 'மீண்டும் முயற்சி',
    went_wrong: 'ஏதோ தவறு நடந்தது. மீண்டும் முயற்சிக்கவும்.', could_not_save: 'சேமிக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',
    could_not_load: 'திறக்க முடியவில்லை. இணையத்தைப் பாருங்கள்.', offline: 'இணையம் இல்லை. பொத்தான்களால் நிரப்பலாம்.',
    offline_saved: 'போனில் சேமிக்கப்பட்டது, இணையம் வந்ததும் அனுப்பப்படும்.', not_heard: 'மன்னிக்கவும், கேட்கவில்லை. மீண்டும் சொல்லுங்கள்.',
    type_instead: 'சொல்ல நினைப்பதை தட்டச்சு செய்யுங்கள் (சோதனை)', send: 'அனுப்பு',
    choose_language: 'உங்கள் மொழியைத் தேர்ந்தெடுங்கள்', mic_title: 'செயலியுடன் பேசுங்கள்',
    mic_explain: 'செயலியுடன் பேச மைக்ரோஃபோன் தேவை. உங்கள் குரலை செயலி வைத்துக்கொள்ளாது.',
    mic_allow: 'மைக்ரோஃபோனை அனுமதி', mic_skip: 'இப்போது வேண்டாம், பொத்தான்கள்',
    form_amount: 'எவ்வளவு ஆனது?', enter_amount: '₹0 க்கு மேல் தொகையை எழுதுங்கள்.', next: 'அடுத்து', change: 'மாற்று',
    form_category: 'எதற்காக?', form_with: 'யாருடனாவது சேர்ந்தா?', just_me: 'நான் மட்டும்',
    new_name: 'புதியவர்: பெயரை எழுதுங்கள்', form_who_paid: 'யார் பணம் கொடுத்தார்?', me: 'நான் கொடுத்தேன்', they_did: '{name} கொடுத்தார்',
    form_split: 'எப்படி பகிர்வது?', split_equal: 'பாதி பாதி', split_full_they: 'முழுதும் {name} தர வேண்டும்', split_full_me: 'முழுதும் நான் தர வேண்டும்',
    check_title: 'இது சரியா?', big_check: 'இது {amount}. சரியா?', yes: 'ஆம்', no: 'இல்லை', save: 'சேமி',
    summary_amount: 'தொகை', summary_for: 'எதற்காக', summary_with: 'யாருடன்', summary_paid_by: 'யார் கொடுத்தார்', summary_split: 'பகிர்வு',
    cat_food: 'உணவு', cat_travel: 'பயணம்', cat_bills: 'பில்கள்', cat_health: 'மருத்துவம்', cat_shopping: 'ஷாப்பிங்', cat_other: 'மற்றவை',
    with_name: '{name} உடன்', paid_by_name: '{name} கொடுத்தார்', paid_you_back: '{name} திருப்பிக் கொடுத்தார்', you_paid_back: 'நீங்கள் {name} க்கு திருப்பிக் கொடுத்தீர்கள்',
    owes_you: 'உங்களுக்கு {amount} தர வேண்டும்', you_owe: 'நீங்கள் {amount} தர வேண்டும்', settled: 'கணக்கு சரி', paid_back: 'திருப்பிக் கொடுத்தார்',
    they_paid_me: '{name} எனக்குக் கொடுத்தார்', i_paid_them: 'நான் {name} க்குக் கொடுத்தேன்',
    add_person: 'நபரைச் சேர்', add: 'சேர்', no_people: 'இன்னும் யாரும் இல்லை. பணம் பகிர்பவர்களைச் சேருங்கள்.',
    history_empty: 'இன்னும் எதுவும் சேமிக்கப்படவில்லை.', delete: 'நீக்கு', delete_confirm: 'இதை நீக்கவா?', yes_delete: 'ஆம், நீக்கு', keep_it: 'வேண்டாம், வை',
    language: 'மொழி', speech_speed: 'பேசும் வேகம்', slower: 'மெதுவாக', normal: 'சாதாரணம்', faster: 'வேகமாக',
    text_size: 'எழுத்து அளவு', large: 'பெரியது', 'extra-large': 'மிகப் பெரியது', reminder: 'மாதாந்திர நினைவூட்டல்', reminder_day: 'மாதத்தின் தேதி', off: 'அணை',
    family_link: 'குடும்ப உதவியாளர்', family_explain: 'நம்பகமான ஒரு குடும்ப உறுப்பினருக்கு இணைப்பைக் கொடுங்கள். அவர்கள் பார்க்கலாம், மாற்ற முடியாது.',
    create_link: 'இணைப்பை உருவாக்கு', copy: 'இணைப்பை நகலெடு', copied: 'நகலெடுக்கப்பட்டது', share: 'பகிர்', turn_off: 'இணைப்பை நிறுத்து',
    family_title: 'பணக் கணக்கு (பார்க்க மட்டும்)', link_broken: 'இந்த இணைப்பு வேலை செய்யவில்லை.',
  },
  ml: {
    tab_home: 'ഹോം', tab_people: 'ആളുകൾ', tab_history: 'ചരിത്രം', tab_settings: 'ക്രമീകരണം',
    tap_talk: 'തൊട്ട് സംസാരിക്കൂ', try: 'ഇങ്ങനെ പറയൂ:',
    examples: ['പാലിന് 200 കൊടുത്തു', 'രവിയുടെ കൂടെ പച്ചക്കറിക്ക് 500 കൊടുത്തു', 'ഈ മാസം എത്ര ചെലവായി?', 'രവി 200 തിരികെ തന്നു'],
    use_buttons: 'ബട്ടണുകൾ ഉപയോഗിക്കൂ', hear_it: 'കേൾക്കൂ',
    listening: 'ഞാൻ കേൾക്കുന്നു…', thinking: 'ഒരു നിമിഷം…', yes_save: 'അതെ, സേവ് ചെയ്യൂ', no_change: 'വേണ്ട, മാറ്റൂ',
    saved: 'സേവ് ചെയ്തു.', undo: 'തിരിച്ചെടുക്കൂ', undone: 'നീക്കം ചെയ്തു. ഒന്നും സേവ് ചെയ്തിട്ടില്ല.', nothing_to_undo: 'തിരിച്ചെടുക്കാൻ ഒന്നുമില്ല.',
    say_again: 'വീണ്ടും പറയൂ', close: 'അടയ്ക്കൂ', cancel: 'റദ്ദാക്കൂ', try_again: 'വീണ്ടും ശ്രമിക്കൂ',
    went_wrong: 'എന്തോ പിശക് സംഭവിച്ചു. വീണ്ടും ശ്രമിക്കൂ.', could_not_save: 'സേവ് ചെയ്യാനായില്ല. വീണ്ടും ശ്രമിക്കൂ.',
    could_not_load: 'തുറക്കാനായില്ല. ഇന്റർനെറ്റ് നോക്കൂ.', offline: 'ഇന്റർനെറ്റ് ഇല്ല. ബട്ടണുകൾ ഉപയോഗിക്കാം.',
    offline_saved: 'ഫോണിൽ സേവ് ചെയ്തു, ഇന്റർനെറ്റ് വന്നാൽ അയയ്ക്കും.', not_heard: 'ക്ഷമിക്കണം, കേട്ടില്ല. ഒന്നുകൂടി പറയൂ.',
    type_instead: 'പറയാനുള്ളത് ടൈപ്പ് ചെയ്യൂ (ടെസ്റ്റ്)', send: 'അയയ്ക്കൂ',
    choose_language: 'നിങ്ങളുടെ ഭാഷ തിരഞ്ഞെടുക്കൂ', mic_title: 'ആപ്പിനോട് സംസാരിക്കൂ',
    mic_explain: 'ആപ്പിനോട് സംസാരിക്കാൻ മൈക്രോഫോൺ വേണം. ആപ്പ് നിങ്ങളുടെ ശബ്ദം സൂക്ഷിക്കില്ല.',
    mic_allow: 'മൈക്രോഫോൺ അനുവദിക്കൂ', mic_skip: 'ഇപ്പോൾ വേണ്ട, ബട്ടണുകൾ',
    form_amount: 'എത്ര രൂപയായി?', enter_amount: 'ദയവായി ₹0-ൽ കൂടുതൽ തുക എഴുതൂ.', next: 'അടുത്തത്', change: 'മാറ്റൂ',
    form_category: 'എന്തിന്?', form_with: 'ആരുടെയെങ്കിലും കൂടെയായിരുന്നോ?', just_me: 'ഞാൻ മാത്രം',
    new_name: 'പുതിയ ആൾ: പേര് എഴുതൂ', form_who_paid: 'ആരാണ് പണം കൊടുത്തത്?', me: 'ഞാൻ കൊടുത്തു', they_did: '{name} കൊടുത്തു',
    form_split: 'എങ്ങനെ പങ്കിടണം?', split_equal: 'പകുതി പകുതി', split_full_they: 'മുഴുവൻ {name} തരണം', split_full_me: 'മുഴുവൻ ഞാൻ കൊടുക്കണം',
    check_title: 'ഇത് ശരിയാണോ?', big_check: 'ഇത് {amount} ആണ്. ശരിയാണോ?', yes: 'അതെ', no: 'അല്ല', save: 'സേവ് ചെയ്യൂ',
    summary_amount: 'തുക', summary_for: 'എന്തിന്', summary_with: 'ആരുടെ കൂടെ', summary_paid_by: 'ആര് കൊടുത്തു', summary_split: 'പങ്കിടൽ',
    cat_food: 'ഭക്ഷണം', cat_travel: 'യാത്ര', cat_bills: 'ബില്ലുകൾ', cat_health: 'ആരോഗ്യം', cat_shopping: 'ഷോപ്പിംഗ്', cat_other: 'മറ്റുള്ളവ',
    with_name: '{name} കൂടെ', paid_by_name: '{name} കൊടുത്തു', paid_you_back: '{name} തിരികെ തന്നു', you_paid_back: 'നിങ്ങൾ {name} ന് തിരികെ കൊടുത്തു',
    owes_you: 'നിങ്ങൾക്ക് {amount} തരാനുണ്ട്', you_owe: 'നിങ്ങൾ {amount} കൊടുക്കാനുണ്ട്', settled: 'കണക്ക് തീർന്നു', paid_back: 'തിരികെ കൊടുത്തു',
    they_paid_me: '{name} എനിക്ക് തന്നു', i_paid_them: 'ഞാൻ {name} ന് കൊടുത്തു',
    add_person: 'ആളെ ചേർക്കൂ', add: 'ചേർക്കൂ', no_people: 'ഇതുവരെ ആരുമില്ല. പണം പങ്കിടുന്നവരെ ചേർക്കൂ.',
    history_empty: 'ഇതുവരെ ഒന്നും സേവ് ചെയ്തിട്ടില്ല.', delete: 'നീക്കൂ', delete_confirm: 'ഇത് നീക്കണോ?', yes_delete: 'അതെ, നീക്കൂ', keep_it: 'വേണ്ട, വെക്കൂ',
    language: 'ഭാഷ', speech_speed: 'സംസാര വേഗം', slower: 'പതുക്കെ', normal: 'സാധാരണ', faster: 'വേഗത്തിൽ',
    text_size: 'അക്ഷര വലുപ്പം', large: 'വലുത്', 'extra-large': 'വളരെ വലുത്', reminder: 'മാസ ഓർമ്മപ്പെടുത്തൽ', reminder_day: 'മാസത്തിലെ തീയതി', off: 'ഓഫ്',
    family_link: 'കുടുംബ സഹായി', family_explain: 'വിശ്വസ്തനായ ഒരു കുടുംബാംഗത്തിന് ലിങ്ക് നൽകൂ. അവർക്ക് കാണാം, മാറ്റാനാവില്ല.',
    create_link: 'ലിങ്ക് ഉണ്ടാക്കൂ', copy: 'ലിങ്ക് പകർത്തൂ', copied: 'പകർത്തി', share: 'പങ്കിടൂ', turn_off: 'ലിങ്ക് ഓഫ് ചെയ്യൂ',
    family_title: 'പണക്കണക്ക് (കാണാൻ മാത്രം)', link_broken: 'ഈ ലിങ്ക് പ്രവർത്തിക്കുന്നില്ല.',
  },
}

export function t(lang, key, vars = {}) {
  const s = STRINGS[lang.slice(0, 2)]?.[key] ?? STRINGS.en[key] ?? key
  return typeof s === 'string' ? s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? '') : s
}
```

- [ ] **Step 5: Run the check to make sure it passes**

Run: `cd $PB\frontend; npm run check`
Expected: `format and text checks passed`. If `formatDay` gives a slightly different string (for example `Tuesday 24 Nov`), use the exact output this machine's Node produces for `en-IN` in the expectation. The meaning must stay the same: weekday, day number, short month.

- [ ] **Step 6: Write `api.js`**

```js
// Talks to the backend (same origin, Vite proxies /api). Also the offline queue and audio playback.
const TOKEN = 'vm_token'
const QUEUE = 'vm_queue'

export const token = () => localStorage.getItem(TOKEN)

export async function api(path, { method = 'GET', body, form } = {}) {
  const headers = {}
  if (token()) headers.Authorization = `Bearer ${token()}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const res = await fetch('/api' + path, {
    method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
  })
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`)
    err.status = res.status
    throw err
  }
  return res.status === 204 ? null : res.json()
}

export async function ensureGuest(language) {
  if (token()) return
  const { token: newToken } = await api('/guest', { method: 'POST', body: { language } })
  localStorage.setItem(TOKEN, newToken)
}

const readQueue = () => JSON.parse(localStorage.getItem(QUEUE) || '[]')
const writeQueue = q => localStorage.setItem(QUEUE, JSON.stringify(q))

// ponytail: localStorage queue, not IndexedDB; fine for a handful of offline entries
export async function saveEntry(kind, entry) {
  const stamped = { ...entry, [kind === 'settlements' ? 'settled_at' : 'spent_at']: new Date().toISOString() }
  try {
    return { saved: await api('/' + kind, { method: 'POST', body: stamped }) }
  } catch (err) {
    if (err.status) throw err // the server answered with an error: show it
    writeQueue([...readQueue(), { kind, entry: stamped }]) // no connection: keep it on the phone
    return { queued: true }
  }
}

let flushing = false
export async function flushQueue() {
  if (flushing) return
  flushing = true
  try {
    let q = readQueue()
    while (q.length) {
      try {
        await api('/' + q[0].kind, { method: 'POST', body: q[0].entry })
      } catch (err) {
        if (!err.status || err.status >= 500) return // still offline or server down: try again later
        // 4xx: the entry itself is invalid, drop it so the queue cannot jam
      }
      q = q.slice(1)
      writeQueue(q)
    }
  } finally {
    flushing = false
  }
}

export function play(audio) {
  return new Promise(resolve => {
    if (!audio) return resolve()
    const a = new Audio(`data:${audio.mime};base64,${audio.b64}`)
    a.onended = a.onerror = () => resolve()
    a.play().catch(() => resolve())
  })
}

export async function speak(text, language) {
  try {
    const r = await api('/tts', { method: 'POST', body: { text, language } })
    await play(r.audio ? { b64: r.audio, mime: r.mime } : null)
  } catch { /* text is already on screen */ }
}
```

- [ ] **Step 7: Write `Entry.jsx`**

```jsx
import { formatDay, formatInr } from './format.js'
import { t } from './text.js'

export const CAT_ICON = { food: '🍚', travel: '🚌', bills: '💡', health: '💊', shopping: '🛍️', other: '📦' }

// Icon + words + colour class, never colour alone.
export function balanceLabel(balance, lang) {
  const b = Number(balance)
  if (b > 0) return ['⬇️', t(lang, 'owes_you', { amount: formatInr(b) }), 'pos']
  if (b < 0) return ['⬆️', t(lang, 'you_owe', { amount: formatInr(-b) }), 'neg']
  return ['✅', t(lang, 'settled'), '']
}

export default function Entry({ e, lang, children }) {
  const settlement = e.kind === 'settlement'
  const title = settlement
    ? t(lang, e.direction === 'they_paid_me' ? 'paid_you_back' : 'you_paid_back', { name: e.person })
    : (e.item || t(lang, 'cat_' + e.category)) + (e.shop ? ` · ${e.shop}` : '')
  const sub = !settlement && e.person
    ? t(lang, e.paid_by === 'me' ? 'with_name' : 'paid_by_name', { name: e.person })
    : null
  return (
    <li className="entry">
      <span className="icon" aria-hidden>{settlement ? '🤝' : CAT_ICON[e.category]}</span>
      <div className="what">
        <strong>{title}</strong>
        {sub && <span>{sub}</span>}
        <span>{formatDay(e.date, lang)}</span>
      </div>
      <strong className="amount">{formatInr(e.amount)}</strong>
      {children}
    </li>
  )
}
```

- [ ] **Step 8: Write `styles.css`**

```css
/* Big, plain, high contrast. 20px body, 56px buttons, no faint text. */
:root {
  --bg: #fffdf7; --fg: #111; --card: #fff; --line: #222;
  --primary: #0b5d1e; --primary-fg: #fff; --danger: #a10000; --pos: #0b5d1e; --neg: #a10000;
  font-family: system-ui, "Nirmala UI", "Noto Sans", sans-serif;
  font-size: 20px; line-height: 1.4; color: var(--fg); background: #e9e6dc;
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #111; --fg: #fff; --card: #1c1c1c; --line: #ddd; --primary: #3ddc84; --primary-fg: #000;
          --danger: #ff8a80; --pos: #3ddc84; --neg: #ff8a80; background: #000; }
}
* { box-sizing: border-box; }
body { margin: 0; }
.app { max-width: 420px; min-height: 100vh; margin: 0 auto; background: var(--bg); display: flex; flex-direction: column; }
.app.size-extra-large { font-size: 24px; }
main { flex: 1; padding-bottom: 96px; }
.screen { padding: 20px; display: flex; flex-direction: column; gap: 16px; }
h1 { font-size: 1.5em; margin: 0; }
h2 { font-size: 1.2em; margin: 0; }
button, input, select { font: inherit; color: inherit; }
button { min-height: 56px; border: 2px solid var(--line); border-radius: 14px; background: var(--card); padding: 8px 16px; cursor: pointer; }
button:disabled { opacity: .5; }
button:focus-visible, input:focus-visible, select:focus-visible { outline: 4px solid #ffb300; outline-offset: 2px; }
button.big { width: 100%; font-size: 1.1em; font-weight: 700; }
button.primary { background: var(--primary); color: var(--primary-fg); border-color: var(--primary); }
button.danger { border-color: var(--danger); color: var(--danger); }
button.on { background: var(--fg); color: var(--bg); }
button.link { border: none; background: none; text-decoration: underline; }
button.small { min-height: 48px; }
button.cancel { margin-top: 12px; }
input, select { min-height: 56px; width: 100%; border: 2px solid var(--line); border-radius: 12px; padding: 8px 12px; background: var(--card); font-size: 1.1em; }
label { display: flex; flex-direction: column; gap: 8px; font-weight: 700; }
.sentence { font-size: 1.6em; line-height: 1.3; }
.card { border: 2px solid var(--line); border-radius: 14px; padding: 12px 16px; background: var(--card); }
.reminder p { margin: 0 0 8px; font-weight: 700; }
.entries, .people { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.entry { display: grid; grid-template-columns: auto 1fr auto; gap: 4px 12px; align-items: center; border: 2px solid var(--line); border-radius: 14px; padding: 12px; background: var(--card); }
.entry .icon { font-size: 1.6em; }
.entry .what { display: flex; flex-direction: column; }
.entry .amount { font-size: 1.1em; }
.entry button { grid-column: 1 / -1; }
.people li { border: 2px solid var(--line); border-radius: 14px; padding: 12px; display: flex; flex-direction: column; gap: 8px; background: var(--card); }
.pos { color: var(--pos); font-weight: 700; }
.neg { color: var(--neg); font-weight: 700; }
.choices, .tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.tiles button { min-height: 96px; display: flex; flex-direction: column; align-items: center; justify-content: center; font-weight: 700; }
.tiles span { font-size: 2em; }
.summary { display: grid; grid-template-columns: auto 1fr; gap: 8px 16px; margin: 0; font-size: 1.1em; }
.summary dt { font-weight: 700; }
.summary dd { margin: 0; }
.talk-area { display: flex; flex-direction: column; align-items: center; gap: 8px; margin-top: 24px; }
.talk { width: 160px; height: 160px; border-radius: 50%; background: var(--primary); color: var(--primary-fg); border: none; font-size: 1.1em; font-weight: 700; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.talk span { font-size: 2.4em; }
.example { text-align: center; min-height: 2.8em; margin: 0; }
.tabs { position: fixed; bottom: 0; width: 100%; max-width: 420px; display: grid; grid-template-columns: repeat(4, 1fr); background: var(--bg); border-top: 2px solid var(--line); }
.tabs button { border: none; border-radius: 0; display: flex; flex-direction: column; align-items: center; font-size: .8em; min-height: 72px; background: var(--bg); padding: 6px 2px; }
.tabs span { font-size: 1.5em; }
.tabs button.on { background: var(--fg); color: var(--bg); }
.banner { margin: 0; padding: 10px 16px; background: #ffd54f; color: #000; font-weight: 700; }
.error { color: var(--danger); font-weight: 700; margin: 0; }
.overlay { position: fixed; inset: 0; z-index: 10; overflow-y: auto; max-width: 420px; margin: 0 auto; background: var(--bg); }
.reply { font-size: 1.5em; line-height: 1.35; font-weight: 700; min-height: 3em; margin: 0; }
.mic { position: relative; width: 100%; min-height: 96px; font-size: 1.2em; font-weight: 700; }
.mic.on { background: var(--primary); color: var(--primary-fg); }
.ring { position: absolute; inset: -6px; border-radius: 18px; border: 4px solid var(--primary); animation: pulse 1.2s infinite; }
@keyframes pulse { 50% { transform: scale(1.04); opacity: .4; } }
@media (prefers-reduced-motion: reduce) { .ring { animation: none; } }
.url { word-break: break-all; font-size: .85em; margin: 0; }
section { display: flex; flex-direction: column; gap: 10px; }
```

- [ ] **Step 9: Checkpoint (no commit)**

Run: `cd $PB\frontend; npm run check`
Expected: `format and text checks passed`.

---

### Task 10: The app: screens, touch form, voice flow

**Files:**
- Create: `project_build/frontend/src/main.jsx`, `App.jsx`, `TouchForm.jsx`, `recorder.js`, `VoiceFlow.jsx`
- Create: `project_build/frontend/src/screens/FirstLaunch.jsx`, `Home.jsx`, `History.jsx`, `People.jsx`, `Settings.jsx`, `FamilyView.jsx`

**Interfaces:**
- Consumes: everything from Task 9, and every backend route from Tasks 1–7
- Produces: the running app on `http://localhost:5173`, and the family view at `/shared/<token>`. Opening `/#token=<t>` (the seed URL) adopts that guest token.
- Shared rules for the components below:
  - `onClose()` / `onChange()` tell `App` to refresh data.
  - `VoiceFlow` calls `onForm(draft)` to hand over to the touch form.
  - `App` routes settlement drafts to the People tab instead of the form.

- [ ] **Step 1: Write `main.jsx` and `App.jsx`**

`project_build/frontend/src/main.jsx`:
```jsx
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'

// The seed script prints /#token=...; adopt it once, then clean the URL.
const m = location.hash.match(/token=([\w-]+)/)
if (m) {
  localStorage.setItem('vm_token', m[1])
  localStorage.removeItem('vm_settings')
  history.replaceState(null, '', '/')
}
// No StrictMode: it runs effects twice in development, which would start the microphone twice.
createRoot(document.getElementById('root')).render(<App />)
```

`project_build/frontend/src/App.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { api, flushQueue, token } from './api.js'
import { t } from './text.js'
import FirstLaunch from './screens/FirstLaunch.jsx'
import Home from './screens/Home.jsx'
import People from './screens/People.jsx'
import History from './screens/History.jsx'
import Settings from './screens/Settings.jsx'
import FamilyView from './screens/FamilyView.jsx'
import VoiceFlow from './VoiceFlow.jsx'
import TouchForm from './TouchForm.jsx'

const TABS = [['home', '🏠'], ['people', '👥'], ['history', '📜'], ['settings', '⚙️']]

export default function App() {
  if (location.pathname.startsWith('/shared/')) return <FamilyView token={location.pathname.split('/')[2]} />
  return <MainApp />
}

function MainApp() {
  const [settings, setSettingsState] = useState(() => JSON.parse(localStorage.getItem('vm_settings') || 'null'))
  const [hasToken, setHasToken] = useState(!!token())
  const [tab, setTab] = useState('home')
  const [overlay, setOverlay] = useState(null) // {type: 'voice'} | {type: 'form', draft}
  const [online, setOnline] = useState(navigator.onLine)
  const [stub, setStub] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const bump = () => setRefresh(r => r + 1)

  const setSettings = s => { localStorage.setItem('vm_settings', JSON.stringify(s)); setSettingsState(s) }
  const loadSettings = () => api('/settings').then(setSettings).catch(err => {
    if (err.status === 401) {
      localStorage.removeItem('vm_token'); localStorage.removeItem('vm_settings')
      setHasToken(false); setSettingsState(null)
    }
  })

  useEffect(() => {
    if (hasToken) loadSettings()
    api('/health').then(h => setStub(h.stub)).catch(() => {})
    flushQueue().then(bump)
    const on = () => { setOnline(true); flushQueue().then(bump) }
    const off = () => setOnline(false)
    addEventListener('online', on)
    addEventListener('offline', off)
    return () => { removeEventListener('online', on); removeEventListener('offline', off) }
  }, [])

  if (!hasToken) return <FirstLaunch onDone={() => { setHasToken(true); loadSettings() }} />
  if (!settings) return <div className="app"><p className="screen">…</p></div>

  const lang = settings.language
  const done = () => { setOverlay(null); bump() }
  const openForm = draft => {
    if (draft?.kind === 'settlement') { setOverlay(null); setTab('people') } // settle-ups are entered on the People tab
    else setOverlay({ type: 'form', draft: draft || {} })
  }
  const talk = () => (online ? setOverlay({ type: 'voice' }) : openForm({}))

  return (
    <div className={`app size-${settings.text_size}`} lang={lang.slice(0, 2)}>
      {!online && <p className="banner" role="status">{t(lang, 'offline')}</p>}
      <main>
        {tab === 'home' && <Home lang={lang} refresh={refresh} onTalk={talk} onForm={() => openForm({})} />}
        {tab === 'people' && <People lang={lang} refresh={refresh} onChange={bump} />}
        {tab === 'history' && <History lang={lang} refresh={refresh} onChange={bump} />}
        {tab === 'settings' && <Settings settings={settings} onSave={setSettings} />}
      </main>
      <nav className="tabs">
        {TABS.map(([key, icon]) => (
          <button key={key} className={tab === key ? 'on' : ''} aria-current={tab === key ? 'page' : undefined} onClick={() => setTab(key)}>
            <span aria-hidden>{icon}</span>{t(lang, 'tab_' + key)}
          </button>
        ))}
      </nav>
      {overlay?.type === 'voice' && <VoiceFlow lang={lang} stub={stub} onClose={done} onForm={openForm} />}
      {overlay?.type === 'form' && <TouchForm lang={lang} draft={overlay.draft} onClose={done} />}
    </div>
  )
}
```

- [ ] **Step 2: Write `FirstLaunch.jsx` and `Home.jsx`**

`project_build/frontend/src/screens/FirstLaunch.jsx`:
```jsx
import { useState } from 'react'
import { ensureGuest } from '../api.js'
import { LANGS, t } from '../text.js'

// Language first (each name in its own script), then one screen explaining the microphone. The guest account is silent.
export default function FirstLaunch({ onDone }) {
  const [lang, setLang] = useState(null)
  const [error, setError] = useState(false)

  if (!lang) return (
    <div className="app"><div className="screen">
      <h1>{t('en-IN', 'choose_language')} · भाषा चुनें</h1>
      {LANGS.map(([code, name]) => (
        <button key={code} className="big" lang={code.slice(0, 2)}
          onClick={async () => { try { await ensureGuest(code); setLang(code) } catch { setError(true) } }}>{name}</button>
      ))}
      {error && <p className="error" role="alert">{t('en-IN', 'could_not_load')}</p>}
    </div></div>
  )

  const allow = async () => {
    try { (await navigator.mediaDevices.getUserMedia({ audio: true })).getTracks().forEach(tr => tr.stop()) } catch { /* buttons still work */ }
    onDone()
  }
  return (
    <div className="app" lang={lang.slice(0, 2)}><div className="screen">
      <h1>🎤 {t(lang, 'mic_title')}</h1>
      <p>{t(lang, 'mic_explain')}</p>
      <button className="big primary" onClick={allow}>{t(lang, 'mic_allow')}</button>
      <button className="big" onClick={onDone}>{t(lang, 'mic_skip')}</button>
    </div></div>
  )
}
```

`project_build/frontend/src/screens/Home.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { api, speak } from '../api.js'
import { t } from '../text.js'
import Entry from '../Entry.jsx'

export default function Home({ lang, refresh, onTalk, onForm }) {
  const [data, setData] = useState(null)
  const [failed, setFailed] = useState(false)
  const [n, setN] = useState(0)
  useEffect(() => {
    api('/home').then(d => {
      if (d.reminder) sessionStorage.setItem('vm_reminder', d.reminder) // the server sends it once a month; keep it for this visit
      setData(d); setFailed(false)
    }).catch(() => setFailed(true))
  }, [refresh])
  useEffect(() => { const id = setInterval(() => setN(i => i + 1), 4000); return () => clearInterval(id) }, [])
  const reminder = data?.reminder || sessionStorage.getItem('vm_reminder')
  const examples = t(lang, 'examples')
  return (
    <div className="screen home">
      <h1 className="sentence">{data ? data.sentence : failed ? t(lang, 'could_not_load') : '…'}</h1>
      {reminder && (
        <div className="card reminder" role="status">
          <p>🔔 {reminder}</p>
          <button onClick={() => speak(reminder, lang)}>🔊 {t(lang, 'hear_it')}</button>
        </div>
      )}
      {data?.recent?.length > 0 && <ul className="entries">{data.recent.map(e => <Entry key={e.kind + e.id} e={e} lang={lang} />)}</ul>}
      <div className="talk-area">
        <button className="talk" onClick={onTalk}><span aria-hidden>🎤</span>{t(lang, 'tap_talk')}</button>
        <p className="example">{t(lang, 'try')} “{examples[n % examples.length]}”</p>
        <button className="link" onClick={onForm}>✍️ {t(lang, 'use_buttons')}</button>
      </div>
    </div>
  )
}
```

- [ ] **Step 3: Write `History.jsx`, `People.jsx`, `Settings.jsx`, `FamilyView.jsx`**

`project_build/frontend/src/screens/History.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { t } from '../text.js'
import Entry from '../Entry.jsx'

export default function History({ lang, refresh, onChange }) {
  const [items, setItems] = useState(null)
  const [failed, setFailed] = useState(false)
  const [asking, setAsking] = useState(null)
  useEffect(() => { api('/history').then(setItems).catch(() => setFailed(true)) }, [refresh])

  if (asking) return ( // big in-app confirmation, never the browser's confirm()
    <div className="screen">
      <h1>{t(lang, 'delete_confirm')}</h1>
      <ul className="entries"><Entry e={asking} lang={lang} /></ul>
      <button className="big danger" onClick={async () => {
        try { await api(`/${asking.kind}s/${asking.id}`, { method: 'DELETE' }) } catch { setFailed(true) }
        setAsking(null); onChange()
      }}>🗑️ {t(lang, 'yes_delete')}</button>
      <button className="big" onClick={() => setAsking(null)}>{t(lang, 'keep_it')}</button>
    </div>
  )
  return (
    <div className="screen">
      <h1>{t(lang, 'tab_history')}</h1>
      {failed && <p className="error" role="alert">{t(lang, 'could_not_load')}</p>}
      {items?.length === 0 && <p>{t(lang, 'history_empty')}</p>}
      <ul className="entries">
        {items?.map(e => (
          <Entry key={e.kind + e.id} e={e} lang={lang}>
            <button className="small danger" onClick={() => setAsking(e)}>🗑️ {t(lang, 'delete')}</button>
          </Entry>
        ))}
      </ul>
    </div>
  )
}
```

`project_build/frontend/src/screens/People.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { api, saveEntry } from '../api.js'
import { t } from '../text.js'
import { balanceLabel } from '../Entry.jsx'

export default function People({ lang, refresh, onChange }) {
  const [people, setPeople] = useState(null)
  const [name, setName] = useState('')
  const [settling, setSettling] = useState(null)
  useEffect(() => { api('/people').then(setPeople).catch(() => {}) }, [refresh])

  if (settling) return <SettleForm lang={lang} person={settling} onClose={() => { setSettling(null); onChange() }} />
  const add = async e => {
    e.preventDefault()
    if (!name.trim()) return
    try { await api('/people', { method: 'POST', body: { name: name.trim() } }) } catch { /* already saved */ }
    setName(''); onChange()
  }
  return (
    <div className="screen">
      <h1>{t(lang, 'tab_people')}</h1>
      {people?.length === 0 && <p>{t(lang, 'no_people')}</p>}
      <ul className="people">
        {people?.map(p => {
          const [icon, label, cls] = balanceLabel(p.balance, lang)
          return (
            <li key={p.id}>
              <strong>{p.name}</strong>
              <span className={cls}><span aria-hidden>{icon}</span> {label}</span>
              <button onClick={() => setSettling(p)}>🤝 {t(lang, 'paid_back')}</button>
            </li>
          )
        })}
      </ul>
      <form onSubmit={add} className="screen" style={{ padding: 0 }}>
        <label>{t(lang, 'add_person')}<input value={name} maxLength={50} onChange={e => setName(e.target.value)} /></label>
        <button className="big">➕ {t(lang, 'add')}</button>
      </form>
    </div>
  )
}

function SettleForm({ lang, person, onClose }) {
  const balance = Number(person.balance)
  const [direction, setDirection] = useState(balance < 0 ? 'i_paid_them' : 'they_paid_me')
  const [amount, setAmount] = useState(balance ? String(Math.abs(balance)) : '')
  const [msg, setMsg] = useState(null)
  const save = async () => {
    const a = Number(amount)
    if (!(a > 0)) return setMsg(t(lang, 'enter_amount'))
    try {
      const r = await saveEntry('settlements', { person_id: person.id, amount: a.toFixed(2), direction, input_method: 'touch' })
      if (r.queued) { setMsg(t(lang, 'offline_saved')); setTimeout(onClose, 2500) } else onClose()
    } catch { setMsg(t(lang, 'could_not_save')) }
  }
  return (
    <div className="screen">
      <h1>🤝 {person.name}</h1>
      <div className="choices">
        <button className={direction === 'they_paid_me' ? 'on' : ''} onClick={() => setDirection('they_paid_me')}>{t(lang, 'they_paid_me', { name: person.name })}</button>
        <button className={direction === 'i_paid_them' ? 'on' : ''} onClick={() => setDirection('i_paid_them')}>{t(lang, 'i_paid_them', { name: person.name })}</button>
      </div>
      <label>{t(lang, 'form_amount')}<input inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value.replace(/[^\d.]/g, ''))} /></label>
      {msg && <p className="error" role="alert">{msg}</p>}
      <button className="big primary" onClick={save}>✅ {t(lang, 'save')}</button>
      <button className="big cancel" onClick={onClose}>{t(lang, 'cancel')}</button>
    </div>
  )
}
```

`project_build/frontend/src/screens/Settings.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { LANGS, t } from '../text.js'

export default function Settings({ settings, onSave }) {
  const lang = settings.language
  const [link, setLink] = useState(null)
  const [copied, setCopied] = useState(false)
  useEffect(() => { api('/helper-link').then(r => setLink(r.token)).catch(() => {}) }, [])
  const put = patch => api('/settings', { method: 'PUT', body: patch }).then(onSave).catch(() => {})
  const url = link && `${location.origin}/shared/${link}`
  const pick = (value, current) => (value === current ? 'on' : '')
  return (
    <div className="screen">
      <h1>{t(lang, 'tab_settings')}</h1>
      <section>
        <h2>{t(lang, 'language')}</h2>
        <div className="choices">{LANGS.map(([code, name]) => (
          <button key={code} lang={code.slice(0, 2)} className={pick(code, lang)} onClick={() => put({ language: code })}>{name}</button>
        ))}</div>
      </section>
      <section>
        <h2>{t(lang, 'speech_speed')}</h2>
        <div className="choices">{[[0.7, 'slower'], [0.85, 'normal'], [1.0, 'faster']].map(([v, key]) => (
          <button key={key} className={pick(v, settings.speech_rate)} onClick={() => put({ speech_rate: v })}>{t(lang, key)}</button>
        ))}</div>
      </section>
      <section>
        <h2>{t(lang, 'text_size')}</h2>
        <div className="choices">{['large', 'extra-large'].map(v => (
          <button key={v} className={pick(v, settings.text_size)} onClick={() => put({ text_size: v })}>{t(lang, v)}</button>
        ))}</div>
      </section>
      <section>
        <h2>{t(lang, 'reminder')}</h2>
        <label>{t(lang, 'reminder_day')}
          <select value={settings.reminder_day ?? ''} onChange={e => put({ reminder_day: e.target.value ? Number(e.target.value) : null })}>
            <option value="">{t(lang, 'off')}</option>
            {Array.from({ length: 28 }, (_, i) => i + 1).map(d => <option key={d} value={d}>{d}</option>)}
          </select>
        </label>
      </section>
      <section>
        <h2>{t(lang, 'family_link')}</h2>
        <p>{t(lang, 'family_explain')}</p>
        {link ? (
          <>
            <p className="url">{url}</p>
            <button className="big" onClick={async () => { await navigator.clipboard.writeText(url); setCopied(true) }}>📋 {t(lang, copied ? 'copied' : 'copy')}</button>
            {navigator.share && <button className="big" onClick={() => navigator.share({ url }).catch(() => {})}>📤 {t(lang, 'share')}</button>}
            <button className="big danger" onClick={async () => { await api('/helper-link', { method: 'DELETE' }); setLink(null); setCopied(false) }}>⛔ {t(lang, 'turn_off')}</button>
          </>
        ) : (
          <button className="big" onClick={async () => setLink((await api('/helper-link', { method: 'POST' })).token)}>➕ {t(lang, 'create_link')}</button>
        )}
      </section>
    </div>
  )
}
```

`project_build/frontend/src/screens/FamilyView.jsx`:
```jsx
import { useEffect, useState } from 'react'
import Entry, { balanceLabel } from '../Entry.jsx'
import { t } from '../text.js'

// Read-only page for a trusted family member. No buttons that change anything.
export default function FamilyView({ token }) {
  const [d, setD] = useState(null)
  const [bad, setBad] = useState(false)
  useEffect(() => {
    fetch(`/api/shared/${token}`).then(r => (r.ok ? r.json() : Promise.reject(r))).then(setD).catch(() => setBad(true))
  }, [token])
  const lang = d?.language || 'en-IN'
  return (
    <div className="app" lang={lang.slice(0, 2)}><main><div className="screen">
      {bad ? <h1>{t(lang, 'link_broken')}</h1> : !d ? <p>…</p> : (
        <>
          <h1>{t(lang, 'family_title')}{d.name ? ` · ${d.name}` : ''}</h1>
          <p className="sentence">{d.sentence}</p>
          <h2>{t(lang, 'tab_people')}</h2>
          <ul className="people">{d.people.map(p => {
            const [icon, label, cls] = balanceLabel(p.balance, lang)
            return <li key={p.id}><strong>{p.name}</strong><span className={cls}><span aria-hidden>{icon}</span> {label}</span></li>
          })}</ul>
          <h2>{t(lang, 'tab_history')}</h2>
          <ul className="entries">{d.history.map(e => <Entry key={e.kind + e.id} e={e} lang={lang} />)}</ul>
        </>
      )}
    </div></main></div>
  )
}
```

- [ ] **Step 4: Write `TouchForm.jsx`**

```jsx
import { useEffect, useState } from 'react'
import { api, saveEntry } from './api.js'
import { formatInr } from './format.js'
import { t } from './text.js'
import { CAT_ICON } from './Entry.jsx'

const CATS = ['food', 'travel', 'bills', 'health', 'shopping', 'other']

// Backup path: one question per screen. Amount -> Category -> With someone? -> Who paid? -> How to share -> Check.
export default function TouchForm({ lang, draft = {}, onClose }) {
  const [f, setF] = useState({
    amount: draft.amount ? String(Number(draft.amount)) : '',
    category: draft.category || null, item: draft.item || null, shop: draft.shop || null,
    person: draft.person || null, paid_by: draft.paid_by || 'me', split: draft.split === 'full' ? 'full' : 'equal',
  })
  const [step, setStep] = useState('amount')
  const [people, setPeople] = useState([])
  const [newName, setNewName] = useState('')
  const [msg, setMsg] = useState(null)
  useEffect(() => { api('/people').then(setPeople).catch(() => {}) }, [])

  const set = patch => setF(x => ({ ...x, ...patch }))
  const go = s => { setMsg(null); setStep(s) }
  const amount = Number(f.amount)
  const name = f.person
  const fullLabel = () => (f.paid_by === 'me' ? t(lang, 'split_full_they', { name }) : t(lang, 'split_full_me'))

  async function save() {
    const entry = {
      amount: amount.toFixed(2), category: f.category || 'other', item: f.item, shop: f.shop,
      person_name: name, paid_by: name ? f.paid_by : 'me', split: name ? f.split : 'none',
      spoken_text: draft.spoken_text || null, input_method: draft.spoken_text ? 'voice' : 'touch',
    }
    try {
      const r = await saveEntry('expenses', entry)
      setMsg(t(lang, r.queued ? 'offline_saved' : 'saved')); setStep('done')
      setTimeout(onClose, 2500)
    } catch { setMsg(t(lang, 'could_not_save')) }
  }

  let body
  if (step === 'amount') body = <>
    <label>{t(lang, 'form_amount')}
      <input inputMode="decimal" autoFocus value={f.amount} onChange={e => set({ amount: e.target.value.replace(/[^\d.]/g, '') })} />
    </label>
    <button className="big primary" onClick={() => (amount > 0 ? go('category') : setMsg(t(lang, 'enter_amount')))}>{t(lang, 'next')} ➡️</button>
  </>
  else if (step === 'category') body = <>
    <h2>{t(lang, 'form_category')}</h2>
    <div className="tiles">{CATS.map(c => (
      <button key={c} className={f.category === c ? 'on' : ''} onClick={() => { set({ category: c }); go('with') }}>
        <span aria-hidden>{CAT_ICON[c]}</span>{t(lang, 'cat_' + c)}
      </button>
    ))}</div>
  </>
  else if (step === 'with') body = <>
    <h2>{t(lang, 'form_with')}</h2>
    <button className="big" onClick={() => { set({ person: null }); go('check') }}>🙋 {t(lang, 'just_me')}</button>
    {people.map(p => <button key={p.id} className="big" onClick={() => { set({ person: p.name }); go('who') }}>👤 {p.name}</button>)}
    <label>{t(lang, 'new_name')}<input value={newName} maxLength={50} onChange={e => setNewName(e.target.value)} /></label>
    <button className="big" disabled={!newName.trim()} onClick={() => { set({ person: newName.trim() }); go('who') }}>{t(lang, 'next')} ➡️</button>
  </>
  else if (step === 'who') body = <>
    <h2>{t(lang, 'form_who_paid')}</h2>
    <button className="big" onClick={() => { set({ paid_by: 'me' }); go('split') }}>🙋 {t(lang, 'me')}</button>
    <button className="big" onClick={() => { set({ paid_by: 'them' }); go('split') }}>👤 {t(lang, 'they_did', { name })}</button>
  </>
  else if (step === 'split') body = <>
    <h2>{t(lang, 'form_split')}</h2>
    <button className="big" onClick={() => { set({ split: 'equal' }); go('check') }}>➗ {t(lang, 'split_equal')}</button>
    <button className="big" onClick={() => { set({ split: 'full' }); go('check') }}>💯 {fullLabel()}</button>
  </>
  else if (step === 'check') body = <>
    <h2>{t(lang, 'check_title')}</h2>
    <dl className="summary">
      <dt>{t(lang, 'summary_amount')}</dt><dd>{formatInr(amount)}</dd>
      <dt>{t(lang, 'summary_for')}</dt><dd>{CAT_ICON[f.category || 'other']} {f.item || t(lang, 'cat_' + (f.category || 'other'))}</dd>
      {name && <>
        <dt>{t(lang, 'summary_with')}</dt><dd>{name}</dd>
        <dt>{t(lang, 'summary_paid_by')}</dt><dd>{f.paid_by === 'me' ? t(lang, 'me') : t(lang, 'they_did', { name })}</dd>
        <dt>{t(lang, 'summary_split')}</dt><dd>{f.split === 'equal' ? t(lang, 'split_equal') : fullLabel()}</dd>
      </>}
    </dl>
    <button className="big primary" onClick={() => (amount > 10000 ? go('big') : save())}>✅ {t(lang, 'yes_save')}</button>
    <button className="big" onClick={() => go('amount')}>✏️ {t(lang, 'change')}</button>
  </>
  else if (step === 'big') body = <>
    <h2>{t(lang, 'big_check', { amount: formatInr(amount) })}</h2>
    <button className="big primary" onClick={save}>✅ {t(lang, 'yes')}</button>
    <button className="big" onClick={() => go('amount')}>✏️ {t(lang, 'no')}</button>
  </>
  else body = <p className="reply" role="status">{msg}</p>

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label={t(lang, 'use_buttons')}>
      <div className="screen">
        {body}
        {msg && step !== 'done' && <p className="error" role="alert">{msg}</p>}
        {step !== 'done' && <button className="big cancel" onClick={onClose}>{t(lang, 'cancel')}</button>}
      </div>
    </div>
  )
}
```

- [ ] **Step 5: Write `recorder.js`**

```js
// Records one utterance: starts at once, stops after ~1.5 s of quiet (Web Audio AnalyserNode). No holding the button.
// threshold is the calibration knob: raise it if room noise keeps recording going, lower it for soft voices.
export async function record({ silenceMs = 1500, noSpeechMs = 7000, maxMs = 15000, threshold = 12 } = {}) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const rec = new MediaRecorder(stream)
  const chunks = []
  rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data) }
  const ctx = new AudioContext()
  const analyser = ctx.createAnalyser()
  analyser.fftSize = 2048
  ctx.createMediaStreamSource(stream).connect(analyser)
  const buf = new Uint8Array(analyser.fftSize)
  const start = performance.now()
  let lastSound = start
  let heard = false

  const done = new Promise(resolve => {
    rec.onstop = () => {
      stream.getTracks().forEach(tr => tr.stop())
      ctx.close()
      navigator.vibrate?.(60)
      resolve({ blob: new Blob(chunks, { type: rec.mimeType || 'audio/webm' }), heard })
    }
  })
  const tick = () => {
    if (rec.state !== 'recording') return
    analyser.getByteTimeDomainData(buf)
    let peak = 0
    for (const v of buf) peak = Math.max(peak, Math.abs(v - 128))
    const now = performance.now()
    if (peak > threshold) { lastSound = now; heard = true }
    if ((heard && now - lastSound > silenceMs) || (!heard && now - start > noSpeechMs) || now - start > maxMs) return rec.stop()
    setTimeout(tick, 50)
  }
  rec.start()
  navigator.vibrate?.(60)
  tick()
  return { done, stop: () => { if (rec.state === 'recording') rec.stop() } }
}
```

- [ ] **Step 6: Write `VoiceFlow.jsx`**

```jsx
import { useEffect, useRef, useState } from 'react'
import { api, play, saveEntry } from './api.js'
import { record } from './recorder.js'
import { t } from './text.js'

// Full-screen voice conversation. The server is stateless: this component keeps the draft
// and follows `next` from /api/voice. In stub mode a text box replaces the microphone.
export default function VoiceFlow({ lang, stub, onClose, onForm }) {
  const [phase, setPhase] = useState('start')
  const [mic, setMic] = useState(false)
  const [reply, setReply] = useState('')
  const [choices, setChoices] = useState([])
  const [typed, setTyped] = useState('')
  const s = useRef({ draft: {}, expect: 'anything', tries: 0, lastAsk: null, audio: null, bigText: null,
                     saved: null, rec: null, turn: 0, closed: false, phase: 'start', prev: 'start' }).current
  const timer = useRef(null)

  useEffect(() => {
    listen()
    return () => { s.closed = true; s.turn++; s.rec?.stop(); clearTimeout(timer.current) }
  }, [])

  const go = p => { s.phase = p; setPhase(p) }
  const speakThen = next => play(s.audio).then(() => { if (!s.closed && next) next() })

  async function listen() {
    const my = ++s.turn
    setMic(true)
    if (stub) return // the typed form below sends instead
    try {
      s.rec = await record()
      if (my !== s.turn) return s.rec.stop()
      const { blob, heard } = await s.rec.done
      if (my !== s.turn || s.closed) return
      setMic(false)
      if (heard) send(blob)
      else { s.audio = null; failTry(t(lang, 'not_heard')) }
    } catch {
      if (my === s.turn && !s.closed) { setMic(false); onForm(s.draft) } // no microphone: use the touch form
    }
  }
  function stopListening() { s.turn++; s.rec?.stop(); s.rec = null; setMic(false) }

  function sendTyped(e) {
    e.preventDefault()
    if (!typed.trim()) return
    s.turn++; setMic(false)
    send(new Blob([typed.trim()], { type: 'text/plain' }))
    setTyped('')
  }

  async function send(blob) {
    clearTimeout(timer.current)
    s.prev = s.phase
    go('thinking')
    const form = new FormData()
    form.append('audio', blob, stub ? 'typed.txt' : 'speech.webm')
    form.append('draft', JSON.stringify(s.draft))
    form.append('expect', s.expect)
    try { handle(await api('/voice', { method: 'POST', form })) }
    catch (err) { setReply(t(lang, err.status ? 'went_wrong' : 'offline')); go('error') }
  }

  function failTry(text) {
    s.tries += 1
    if (s.tries >= 2) return onForm(s.draft) // two failed tries: the touch form, with what we understood
    setReply(text); go('retry'); speakThen(listen)
  }

  function handle(res) {
    if (res.next === 'repeat') { go(s.prev); return speakThen(null) }
    if (res.next === 'undo') return undo()
    if (res.draft) s.draft = res.draft
    if (res.next === 'save') return yes()
    if (res.next === 'form') return onForm(s.draft)
    s.audio = res.reply_audio ? { b64: res.reply_audio, mime: res.reply_mime } : null
    if (res.next === 'retry') return failTry(res.reply_text)
    setReply(res.reply_text)
    if (res.next === 'ask') {
      if (s.lastAsk === res.expect && ++s.tries >= 2) return onForm(s.draft)
      s.lastAsk = res.expect; s.expect = res.expect; go('ask'); return speakThen(listen)
    }
    if (res.next === 'choose_person') { s.expect = 'person'; setChoices(res.choices); go('choose'); return speakThen(listen) }
    if (res.next === 'confirm') {
      s.expect = 'yes_no'; s.bigText = res.big_check_text; s.tries = 0; s.lastAsk = null
      go('confirm'); return speakThen(listen)
    }
    s.expect = 'anything'; go('answer'); speakThen(null) // 'answer'
  }

  async function yes() {
    stopListening()
    if (Number(s.draft.amount) > 10000 && s.bigText && s.expect !== 'big_yes_no') { // big amounts: ask twice
      s.expect = 'big_yes_no'; s.audio = null
      setReply(s.bigText); go('big')
      try {
        const r = await api('/tts', { method: 'POST', body: { text: s.bigText, language: lang } })
        if (r.audio) s.audio = { b64: r.audio, mime: r.mime }
      } catch { /* the question is on screen */ }
      return speakThen(listen)
    }
    save()
  }

  async function save() {
    go('thinking')
    const d = s.draft
    const kind = d.kind === 'settlement' ? 'settlements' : 'expenses'
    const entry = kind === 'settlements'
      ? { amount: d.amount, person_name: d.person, direction: d.direction, spoken_text: d.spoken_text, input_method: 'voice' }
      : { amount: d.amount, category: d.category, item: d.item, shop: d.shop, person_name: d.person,
          paid_by: d.paid_by, split: d.split, spoken_text: d.spoken_text, input_method: 'voice' }
    try {
      const r = await saveEntry(kind, entry)
      s.saved = r.saved ? { kind, id: r.saved.id } : null
      s.draft = {}; s.expect = 'anything'; s.tries = 0; s.audio = null
      setReply(t(lang, r.queued ? 'offline_saved' : 'saved')); go('saved')
      timer.current = setTimeout(onClose, 15000)
      if (r.saved) listen() // they can just say "undo", or start the next entry
    } catch { setReply(t(lang, 'could_not_save')); go('save_error') } // the draft is kept
  }

  async function undo() {
    stopListening(); clearTimeout(timer.current)
    if (!s.saved) { setReply(t(lang, 'nothing_to_undo')); return go('answer') }
    try {
      await api(`/${s.saved.kind}/${s.saved.id}`, { method: 'DELETE' })
      s.saved = null; setReply(t(lang, 'undone')); go('answer')
    } catch { setReply(t(lang, 'went_wrong')); go('error') }
  }

  function choose(name) {
    stopListening(); go('thinking')
    s.draft = { ...s.draft, person: name, person_ok: true }
    api('/draft', { method: 'POST', body: { draft: s.draft } }).then(handle).catch(() => onForm(s.draft))
  }

  const canReplay = s.audio && ['ask', 'choose', 'confirm', 'big', 'answer', 'retry'].includes(phase)
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label={t(lang, 'tap_talk')}>
      <div className="screen">
        <p className="reply" aria-live="polite">{phase === 'thinking' ? `⏳ ${t(lang, 'thinking')}` : reply}</p>
        {phase === 'choose' && <div className="choices">{choices.map(c => <button key={c} className="big" onClick={() => choose(c)}>👤 {c}</button>)}</div>}
        {(phase === 'confirm' || phase === 'big') && <>
          <button className="big primary" onClick={yes}>✅ {t(lang, 'yes_save')}</button>
          <button className="big" onClick={() => { stopListening(); onForm(s.draft) }}>✏️ {t(lang, 'no_change')}</button>
        </>}
        {phase === 'saved' && s.saved && <button className="big" onClick={undo}>↩️ {t(lang, 'undo')}</button>}
        {phase === 'save_error' && <button className="big primary" onClick={save}>🔁 {t(lang, 'try_again')}</button>}
        {canReplay && <button className="big" onClick={() => play(s.audio)}>🔊 {t(lang, 'say_again')}</button>}
        {mic && stub && (
          <form className="screen" style={{ padding: 0 }} onSubmit={sendTyped}>
            <label>{t(lang, 'type_instead')}<input autoFocus value={typed} onChange={e => setTyped(e.target.value)} /></label>
            <button className="big primary">{t(lang, 'send')}</button>
          </form>
        )}
        {mic && !stub && <button className="mic on" onClick={() => s.rec?.stop()}><span className="ring" aria-hidden />🎤 {t(lang, 'listening')}</button>}
        {!mic && phase !== 'thinking' && <button className="mic" onClick={listen}>🎤 {t(lang, 'tap_talk')}</button>}
        <button className="big cancel" onClick={() => { stopListening(); onClose() }}>{t(lang, 'close')}</button>
      </div>
    </div>
  )
}
```

- [ ] **Step 7: Build to catch errors**

Run: `cd $PB\frontend; npm run build`
Expected: `✓ built in ...`, no errors. Fix any import or JSX error it reports before going on.

- [ ] **Step 8: Smoke-test in the browser (stub mode)**

In two PowerShell windows:
```powershell
cd $PB\backend; .venv\Scripts\python -m uvicorn main:app --port 8000 --reload
```
```powershell
cd $PB\frontend; npm run dev
```
Open `http://localhost:5173` in Chrome (narrow the window, or use DevTools device mode at about 390px wide). Check each of these:
1. Language buttons, then the microphone screen, then Home: "You have not spent anything this month.", 4 tabs with icons and words.
2. **Tap and talk** shows the test text box (stub mode). Type `I paid 1,200 rupees for groceries at City Mart` and press Send. The screen shows exactly "You paid 1,200 rupees for groceries at City Mart. Shall I save it?" with YES, SAVE and NO, CHANGE IT.
3. YES, SAVE shows "Saved." and UNDO. UNDO shows "Removed…", and History is empty.

- [ ] **Step 9: Checkpoint (no commit)**

---

### Task 11: End-to-end check in stub mode (gameplan section 11)

**Files:** none (fix anything that fails in the file responsible, then rerun `pytest` and `npm run build`)

- [ ] **Step 1: Run every automated check**

Run: `cd $PB\backend; .venv\Scripts\python -m pytest -q` then `cd $PB\frontend; npm run check; npm run build`
Expected: `67 passed` (or 66 plus 1 skipped), `format and text checks passed`, and `✓ built`.

- [ ] **Step 2: Walk the demo flows in the browser (both servers running, stub mode)**

Type each sentence into the test text box. Check the result shown after the arrow:
1. `I paid 500 for groceries with Ravi`, then `yes`: the People tab shows Ravi "⬇️ owes you ₹250".
2. `Ravi paid me back 200`, then YES: Ravi shows "owes you ₹50".
3. `I paid 15000 for rent`, then YES: the second check "That is 15,000 rupees. Is that right?" appears. YES saves.
4. `How much did I spend this month?` gives a one-sentence answer with the right total (compare it with History).
5. `What will I spend on groceries next month?` gives "I need three months of entries…" for this new guest.
6. `blah`, then `blah` again: the touch form opens.
7. `I bought groceries`, then `blah`, then `blah`: after two failed tries the touch form opens, with the amount empty and Food chosen when you reach that step.
8. Touch form: Amount 300, then 🍚 Food, then a new name `Meena`, then "Meena paid", then "I owe all of it", then the check screen, then YES, SAVE. People shows Meena "⬆️ you owe ₹300".
9. Touch form with 20000: the second check screen appears before saving.
10. History: Delete opens a full-screen "Delete this entry?". Yes, delete removes exactly that row.
11. Offline: DevTools → Network → Offline. The yellow banner appears and Tap and talk opens the touch form. Saving shows "Saved on this phone, will send when online". Switch back to Online: the entry appears in History.
12. Settings → Language हिन्दी: the tabs, buttons and Home sentence switch to Hindi. Type a sentence: the read-back is in Hindi with "रुपये". Switch back to English.
13. Settings → Text size Extra large: everything grows. Reminder day 1 saves.
14. Settings → Make a link, then open the URL in a private window. It shows the read-only page with no buttons that change data. Turn off the link, then reload the private window: "This link is not working."
15. Seed demo: run `cd $PB\backend; .venv\Scripts\python seed.py` and open the printed URL. Home shows "This month you spent …" and the reminder "It is the Nth. You owe Ravi 450 rupees." People shows Ravi / Meena / Arjun as you owe ₹450 / owes you ₹250 / settled up.
16. No secrets in the bundle: `Select-String -Path $PB\frontend\dist\assets\*.js -Pattern "sk-ant","api-subscription-key","GOOGLE_API_KEY"` returns nothing.

- [ ] **Step 3: Checkpoint (no commit)**

Write down any item that failed and the fix made.

---

### Task 12: Real services (needs the API keys)

**Files:**
- Modify: `project_build/.env` (the user adds keys; never print them)
- Possibly modify: `project_build/backend/understand.py` / `speech.py`, only if a live call shows a request-shape error

- [ ] **Step 1: Turn on real mode**

Ask the user to put `SARVAM_API_KEY`, `ANTHROPIC_API_KEY` and (optionally) `GOOGLE_API_KEY` into `project_build/.env` and set `STUB_AI=0`. Restart uvicorn. `GET /api/health` should now show `"stub": false`.

- [ ] **Step 2: Live Claude check**

Run:
```powershell
cd $PB\backend
.venv\Scripts\python -c "from datetime import date; import understand as u; print(u.parse('Ravi ne 500 diye for sabzi', ['Ravi'], date.today())); print(u.parse('paanch sau ka doodh liya', [], date.today()))"
```
Expected:
- first line: `intent='add_expense' amount=500.0 ... category='food' person='Ravi' paid_by='them' ...`
- second line: `intent='add_expense' amount=500.0 ... category='food'`

If it prints `intent='unknown'` and the log shows a 400, read the error message:
- If it rejects `fallbacks`/`betas`, switch both calls to `client().messages.create(...)` without those two arguments.
- If it rejects the schema, change `_opt` to `{"type": [type, "null"]}` form.

Re-run until both lines parse. Then run the same for one Tamil and one Malayalam sentence typed in their scripts.

- [ ] **Step 3: Live speech check**

Run:
```powershell
.venv\Scripts\python -c "import base64, speech; a, m = speech.speak('You paid 1,200 rupees for groceries. Shall I save it?', 'en-IN'); open('check.wav', 'wb').write(base64.b64decode(a)); print(m)"
```
Expected: `audio/wav`. `check.wav` plays the sentence. Delete `check.wav` afterwards.

- [ ] **Step 4: Run the gameplan demo script by voice**

In Chrome at `http://localhost:5173` (localhost is allowed to use the microphone), with the seeded user (Task 8 URL), go through gameplan §10 steps 1–7 by speaking. Check:
- recording stops by itself about 1.5 s after you finish
- the reply is spoken slowly and also shown in big text
- "Say that again" replays it

Then switch the language to Hindi and to Malayalam. In each, make one entry and ask one question. The spoken reply must be in that language.

- [ ] **Step 5: Failure paths**
1. Block the microphone (Chrome site settings) and tap Tap and talk: the touch form opens, and everything still works.
2. Put a wrong `SARVAM_API_KEY` and restart. With a Google key, speech still works through Google. Without one, you get "Sorry, I could not hear that" and then the touch form. Restore the key.
3. Rate limit: 31 quick `/api/tts` calls in a minute; the 31st returns 429. Run `1..31 | % { try { Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/tts -Headers @{Authorization="Bearer <token>"} -ContentType 'application/json' -Body '{"text":"hi","language":"en-IN"}' | Out-Null; 'ok' } catch { $_.Exception.Response.StatusCode.value__ } } | Select-Object -Last 1` with the seed token. Expected: `429`.

- [ ] **Step 6: Checkpoint (no commit)**

Report anything a live service did differently from this plan.

---

### Task 13: Phone over an HTTPS tunnel (after Task 12 passes)

**Files:**
- Modify: `project_build/frontend/vite.config.js` (allow the tunnel host)

- [ ] **Step 1: Allow tunnel hosts in Vite**

Change the `server` line in `vite.config.js` to:
```js
  server: { proxy: { '/api': 'http://127.0.0.1:8000' }, allowedHosts: ['.trycloudflare.com'] },
```

- [ ] **Step 2: Start a tunnel**

Run: `npx cloudflared tunnel --url http://localhost:5173` (it downloads `cloudflared` on first use). It prints an `https://<random>.trycloudflare.com` URL.

- [ ] **Step 3: Test on a phone**

Open the URL on an Android phone in Chrome. Give microphone permission and repeat Task 12 Step 4 by voice. Then open the family link on a second phone. Stop the tunnel when done (Ctrl+C); the URL stops working.

- [ ] **Step 4: Checkpoint (no commit)**

When the user says to commit: add `/project_build/` to the sparse-checkout rules (ask first), then `git add project_build` and commit. `.env` is ignored by `project_build/.gitignore`.
