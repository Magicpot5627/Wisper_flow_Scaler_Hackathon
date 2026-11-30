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
    assert r["next"] == "confirm" and r["draft"]["direction"] == "they_paid_me"


def test_settlement_without_direction_asks_who_paid(guest):
    r = guest.post("/api/draft", json={"draft": {"kind": "settlement", "person": "Ravi", "amount": "200"}})
    assert r.status_code == 200
    reply = r.json()
    assert (reply["next"], reply["expect"], reply["missing"]) == ("ask", "direction", ["direction"])
    assert reply["reply_text"] == "Who paid? Say 'they paid me' or 'I paid them'."
    assert not reply["draft"].get("direction")


def test_tts_stub_returns_no_audio(guest):
    assert guest.post("/api/tts", json={"text": "hello", "language": "en-IN"}).json() == {"audio": None, "mime": None}


def test_hindi_user_gets_hindi_reply(make_guest):
    g = make_guest("hi-IN")
    assert "1,200 रुपये" in say(g, "I paid 1,200 rupees for groceries at City Mart")["reply_text"]


def test_malformed_draft_is_handled(guest):
    r = guest.post("/api/draft", json={"draft": {"kind": "expense", "amount": "200", "person": 123}})
    assert r.status_code == 200 and r.json()["next"] == "confirm"


def test_correction_at_confirm_updates_and_reads_back(guest):
    r = say(guest, "I paid 200 for milk")
    r2 = say(guest, "No, I paid 500 for milk", "yes_no", r["draft"])
    assert r2["next"] == "confirm" and r2["draft"]["amount"] == "500.00"


def test_question_mid_entry_keeps_the_draft(guest):
    r = say(guest, "I bought groceries")
    r2 = say(guest, "How much did I spend this month?", "amount", r["draft"])
    assert r2["next"] == "answer" and r2["draft"]["category"] == "food" and r2["expect"] == "amount"


def test_transcribe_returns_the_words(guest):
    r = guest.post("/api/transcribe", files={"audio": ("typed.txt", b"Ravi.", "text/plain")})
    assert r.json() == {"text": "Ravi."}
    assert guest.post("/api/transcribe", files={"audio": ("typed.txt", b"", "text/plain")}).json() == {"text": None}


def test_settlement_by_voice_keeps_the_reason(guest):
    guest.post("/api/people", json={"name": "Ravi"})
    r = say(guest, "Ravi paid me back 300 for dinner")
    assert r["reply_text"] == "Ravi paid you back 300 rupees for dinner. Shall I save it?"
    assert r["draft"]["item"] == "dinner"
