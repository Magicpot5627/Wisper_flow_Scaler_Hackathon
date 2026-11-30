"""Fixed, parameterised queries. Every number the app says comes from here."""
from datetime import date, datetime, time
from decimal import Decimal

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import money
import templates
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
            "direction": s.direction, "item": s.item, "date": s.settled_at.isoformat(), "input_method": s.input_method}


def history(db: Session, uid: int, date_from: date | None = None, date_to: date | None = None,
            limit: int | None = None, person_id: int | None = None) -> list[dict]:
    names = dict(db.execute(select(Person.id, Person.name).where(Person.user_id == uid)).all())
    eq = select(Expense).where(Expense.user_id == uid).order_by(Expense.spent_at.desc())
    sq = select(Settlement).where(Settlement.user_id == uid).order_by(Settlement.settled_at.desc())
    if date_from:
        eq = eq.where(Expense.spent_at >= day_range(date_from, date_from)[0])
        sq = sq.where(Settlement.settled_at >= day_range(date_from, date_from)[0])
    if date_to:
        eq = eq.where(Expense.spent_at <= day_range(date_to, date_to)[1])
        sq = sq.where(Settlement.settled_at <= day_range(date_to, date_to)[1])
    if person_id is not None:
        eq, sq = eq.where(Expense.person_id == person_id), sq.where(Settlement.person_id == person_id)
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
                shop: str | list[str] | None = None) -> Decimal:
    q = select(func.coalesce(func.sum(Expense.my_share), 0)).where(
        Expense.user_id == uid, Expense.spent_at.between(*day_range(d_from, d_to)))
    if category:
        q = q.where(Expense.category == category)
    if shop:
        q = q.where(Expense.shop.in_([shop] if isinstance(shop, str) else shop))
    return Decimal(db.scalar(q)).quantize(money.CENT)


def by_category(db: Session, uid: int, d_from: date, d_to: date) -> list[tuple[str, Decimal]]:
    total = func.sum(Expense.my_share)
    rows = db.execute(select(Expense.category, total)
                      .where(Expense.user_id == uid, Expense.spent_at.between(*day_range(d_from, d_to)))
                      .group_by(Expense.category).order_by(total.desc())).all()
    return [(c, Decimal(s).quantize(money.CENT)) for c, s in rows if s and s > 0]


def forecast(db: Session, uid: int, category: str | None, today: date) -> dict:
    """Next month = average of the last three full months for this category (pandas)."""
    window = add_months(month_start(today), -3)
    first = db.scalar(select(func.min(Expense.spent_at)).where(Expense.user_id == uid))
    if first is None or first.date() >= add_months(window, 1):
        return {"enough_data": False, "entries_since": first.date().isoformat() if first else None}
    rows = db.execute(select(Expense.spent_at, Expense.my_share).where(
        Expense.user_id == uid, Expense.category == category if category else True,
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


def match_shop(db: Session, uid: int, shop: str | None) -> list[str] | None:
    """Saved shop names the spoken one refers to; several when it matches them equally (e.g. two branches)."""
    if not shop:
        return None
    shops = list(db.scalars(select(Expense.shop).where(Expense.user_id == uid, Expense.shop.is_not(None)).distinct()))
    scored = sorted(((money.similarity(shop, s), s) for s in shops), key=lambda x: (-x[0], x[1]))
    if not scored or scored[0][0] < 0.5:
        return [shop.strip()]  # unknown shop: totals 0, and the answer names what was asked
    return [s for score, s in scored if score >= 0.5 and scored[0][0] - score < 0.1 and (score < 1.0 or score == scored[0][0])]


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
        this = spend_total(db, uid, this_start, today, p.category)
        last = spend_total(db, uid, last_start, date.fromordinal(this_start.toordinal() - 1), p.category)
        return {"question": "compare_last_month", "category": p.category, "this_month_so_far": fmt(this), "last_month": fmt(last),
                "difference": fmt(abs(this - last)),
                "this_month_is": "more" if this > last else "less" if this < last else "same"}
    if p.intent == "ask_forecast":
        return {"question": "forecast_next_month", "category": p.category, **forecast(db, uid, p.category, today)}
    if p.intent == "ask_owe":
        rows = balances(db, uid)
        if p.person:  # match among everyone, so a settled Ravi isn't swapped for Ravindra who owes
            kind, value = money.match_name(p.person, [b["name"] for b in rows])
            wanted = value if kind == "ambiguous" else [value]
            rows = [b for b in rows if b["name"] in wanted]
        else:
            rows = [b for b in rows if b["balance"] != 0]
        return {"question": "owe", "asked_about": p.person, "people": [
            {"name": b["name"], **({"settled": True} if b["balance"] == 0 else
                                   {("owes_you" if b["balance"] > 0 else "you_owe"): fmt(abs(b["balance"]))})} for b in rows]}
    shop = match_shop(db, uid, p.shop)
    return {"question": "spend_total", **period, "category": p.category, "shop": ", ".join(shop) if shop else None,
            "total": fmt(spend_total(db, uid, d_from, d_to, p.category, shop))}

