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
