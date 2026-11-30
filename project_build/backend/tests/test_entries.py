import pytest


@pytest.mark.parametrize("kind, extra", [
    ("expenses", {"category": "food", "person_name": "Ravi"}),
    ("settlements", {"person_name": "Ravi", "direction": "they_paid_me"}),
])
def test_client_id_makes_save_idempotent(guest, kind, extra):
    body = {"amount": "200", "client_id": "same-entry", **extra}
    first = guest.post(f"/api/{kind}", json=body)
    second = guest.post(f"/api/{kind}", json=body)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    rows = guest.get("/api/history").json()
    assert len(rows) == 1 and rows[0]["id"] == first.json()["id"]


@pytest.mark.parametrize("kind, extra", [
    ("expenses", {"category": "food"}),
    ("settlements", {"person_name": "Ravi", "direction": "they_paid_me"}),
])
def test_client_id_is_scoped_to_user(make_guest, kind, extra):
    a, b = make_guest(), make_guest()
    body = {"amount": "200", "client_id": "shared-client-id", **extra}
    first = a.post(f"/api/{kind}", json=body)
    second = b.post(f"/api/{kind}", json=body)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert [r["id"] for r in a.get("/api/history").json()] == [first.json()["id"]]
    assert [r["id"] for r in b.get("/api/history").json()] == [second.json()["id"]]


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


def test_explicit_no_split_with_person_is_kept(guest):
    e = guest.post("/api/expenses", json={"amount": "100", "category": "food", "person_name": "Ravi", "split": "none"}).json()
    assert (e["split"], e["my_share"]) == ("none", "100.00")
    assert guest.get("/api/people").json()[0]["balance"] == "0.00"


def test_blank_person_name_is_rejected(guest):
    assert guest.post("/api/people", json={"name": "   "}).status_code == 422


def test_bad_client_id_and_date_are_422_not_500(guest):
    assert guest.post("/api/expenses", json={"amount": "10", "client_id": ""}).status_code == 422
    assert guest.post("/api/expenses", json={"amount": "10", "spent_at": "0001-01-01T00:00:00"}).status_code == 422


def test_extreme_timezone_date_is_422(guest):
    assert guest.post("/api/expenses", json={"amount": "10", "spent_at": "9999-12-31T23:59:59-12:00"}).status_code == 422


def test_settlement_keeps_its_reason_and_history_filters_by_person(guest):
    s = guest.post("/api/settlements", json={"amount": "300", "person_name": "Ravi", "direction": "they_paid_me", "item": "dinner"}).json()
    assert s["item"] == "dinner"
    guest.post("/api/expenses", json={"amount": "100", "category": "food", "item": "tea", "person_name": "Meena"})
    guest.post("/api/expenses", json={"amount": "50", "category": "food"})
    ravi = next(p["id"] for p in guest.get("/api/people").json() if p["name"] == "Ravi")
    only = guest.get(f"/api/history?person_id={ravi}").json()
    assert [(h["kind"], h["item"]) for h in only] == [("settlement", "dinner")]
