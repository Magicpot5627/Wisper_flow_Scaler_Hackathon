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
    assert f == {"question": "compare_last_month", "category": None, "this_month_so_far": "2,100", "last_month": "3,500",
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


def test_equally_matching_shops_are_added_together(guest):
    add(guest, "100", "food", "2026-11-03T10:00:00", shop="City Mart East")
    add(guest, "200", "food", "2026-11-04T10:00:00", shop="City Mart West")
    with SessionLocal() as db:
        f = questions.answer(db, uid_of(guest), Parsed(intent="ask_spend_total", shop="City Mart"), TODAY)
    assert (f["shop"], f["total"]) == ("City Mart East, City Mart West", "300")


def test_owe_names_the_settled_person_not_a_lookalike(guest):
    import questions
    from understand import Parsed
    from datetime import date
    guest.post("/api/people", json={"name": "Ravi"})
    guest.post("/api/expenses", json={"amount": "200", "person_name": "Ravindra"})
    from db import SessionLocal
    from models import User
    with SessionLocal() as db:
        uid = max(u.id for u in db.query(User).all())
        f = questions.answer(db, uid, Parsed(intent="ask_owe", person="Ravi"), date.today())
    assert f["people"] == [{"name": "Ravi", "settled": True}], f
