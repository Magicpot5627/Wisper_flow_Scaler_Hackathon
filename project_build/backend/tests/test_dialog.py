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
    assert dialog.quick_yes_no("Okay, change it to 500") is None
    assert dialog.quick_yes_no("Shall I save it?") is None
    assert dialog.quick_yes_no("yes save it") == "yes"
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
    assert c["missing"] == ["person", "direction"] and not c["draft"].get("direction")
    assert dialog.complete({"kind": "settlement"}, [])["missing"] == ["person", "amount", "direction"]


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


def test_complete_rejects_nan_amount():
    assert dialog.complete({"kind": "expense", "amount": "NaN"}, [])["missing"] == ["amount"]


def test_malayalam_strings_use_malayalam_script_only():
    import re
    for key, by_lang in templates.T.items():
        assert not re.search(r"[஀-௿]", by_lang["ml-IN"]), key


def test_yes_with_a_number_is_a_correction():
    assert dialog.quick_yes_no("yes, 500") is None
    assert dialog.quick_yes_no("no 500") is None


def test_complete_cleans_what_the_phone_sends():
    d = dialog.complete({"kind": "expense", "amount": 100, "person": True, "item": "x" * 80}, [])["draft"]
    assert d["amount"] == "100.00" and d["person"] is None and len(d["item"]) == 60  # saves without a 422
    assert dialog.complete({"kind": "expense", "amount": "100000001"}, [])["missing"] == ["amount"]


def test_no_problem_means_yes_and_bad_draft_values_are_dropped():
    assert dialog.quick_yes_no("no problem") == "yes"
    d = dialog.complete({"kind": "expense", "amount": "100", "person": "Ravi", "paid_by": "Them", "category": "rent"}, ["Ravi"])["draft"]
    assert d["paid_by"] == "me" and d["category"] == "other"


def test_confirm_settlement_reads_back_the_reason():
    d = {"kind": "settlement", "amount": "300.00", "person": "Ravi", "direction": "they_paid_me", "item": "dinner"}
    assert templates.confirm_text(d, "en-IN") == "Ravi paid you back 300 rupees for dinner. Shall I save it?"
    assert "dinner" in templates.confirm_text({**d, "direction": "i_paid_them"}, "ml-IN")


def test_every_template_has_kannada_in_kannada_script():
    import re
    for key, by_lang in {**templates.T, **templates.CATEGORY_WORDS}.items():
        kn = by_lang.get("kn-IN")
        assert kn is not None, key
        assert not re.search(r"[஀-௿ఀ-౿ഀ-ൿ]", kn), key  # no Tamil, Telugu or Malayalam letters
        assert set(re.findall(r"\{\w+\}", kn)) == set(re.findall(r"\{\w+\}", by_lang["en-IN"])), key
