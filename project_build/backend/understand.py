"""Turns a transcript into structured fields, and writes answer sentences.
Real mode uses Claude (added in Task 6). Stub mode uses a small English-only parser, for tests and key-less development."""
import json
import logging
import re
from datetime import date, timedelta
from typing import Literal, Optional

from pydantic import BaseModel

from db import STUB_AI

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
        return Parsed(intent="add_settlement", amount=amount, item=item, person=person, direction=direction)
    if amount is not None or re.search(r"\b(paid|bought|spent|gave)\b", t):
        paid_by = "them" if person and t.startswith(person.lower()) else "me"
        split = ("full" if "all of it" in t or "owes all" in t else "equal") if person else None
        return Parsed(intent="add_expense", amount=amount, item=item, category=category, shop=shop,
                      person=person, paid_by=paid_by, split=split)
    if person and len(raw.split()) <= 2:
        return Parsed(intent="unknown", person=person)
    return Parsed(intent="unknown")


log = logging.getLogger("understand")
MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
LANG_NAMES = {"en-IN": "English", "hi-IN": "Hindi", "te-IN": "Telugu", "ta-IN": "Tamil", "ml-IN": "Malayalam", "kn-IN": "Kannada"}

PARSE_SYSTEM = """You turn one spoken sentence from a money-tracking app into JSON. Users are in India and speak English, Hindi, Telugu, Tamil, Malayalam or Kannada, often mixed (for example "Ravi ne 500 diye for sabzi"), sometimes with regional dialect.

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
- item: the thing bought, or for add_settlement the reason given ("for dinner" -> "dinner"), a few words, as the user said it.
- category: food (groceries, vegetables, sabzi, milk, restaurant), travel (auto, bus, train, taxi, petrol), bills (electricity, phone, gas, water, rent), health (medicine, doctor, hospital, tests), shopping (clothes, household things), other.
- shop: the shop or place name.
- person: the other person's name as spoken; if it is clearly one of the saved people, use that spelling.
- paid_by: "me" if the user paid, "them" if the other person paid.
- split: "equal" when shared with a person ("with Ravi"), "full" when the side that did not pay owes all of it ("he owes all of it", "I paid for Ravi's medicine"), "none" when there is no person.
- direction: for add_settlement only.
When asked_for is "direction", "they paid me"/"he gave me" means they_paid_me and "I paid them"/"I gave" means i_paid_them; keep intent add_settlement.
- date_from, date_to: ISO dates for questions about a period, worked out from today's date ("last week" is Monday to Sunday of the previous week).
If the app just asked for one detail ("Asked for"), a short reply such as "500" or "Ravi" fills that detail; use the draft's intent (add_expense or add_settlement)."""

ANSWER_SYSTEM = """You answer a money question for an app used by older people and people with little schooling in India.
Write one or two short, plain sentences in {language}, in that language's own script. Use only the facts given; never calculate or invent a number. Write each amount as the digits given, followed by the word for rupees in {language}; never use the ₹ sign. Name categories in everyday words. If enough_data is false, kindly say you need three months of entries to make an estimate. If there is nothing to report, say so plainly. Reply with the sentence only: no notes, no headings, and no XML or other tags."""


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
            # The fixed instructions are cached (5 min), so repeat calls bill them at a fraction of the price.
            system=[{"type": "text", "text": PARSE_SYSTEM, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": context}],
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
        return f"Next month you will probably spend about {f['estimate']} rupees" + (f" on {f['category']}." if f['category'] else ".")
    if q == "owe":
        if not f["people"]:
            return "Everyone is settled up." if not f.get("asked_about") else f"I could not find {f['asked_about']}."
        parts = [f"{p['name']} is settled up" if p.get("settled") else f"{p['name']} owes you {p['owes_you']} rupees" if "owes_you" in p
                 else f"You owe {p['name']} {p['you_owe']} rupees" for p in f["people"][:3]]
        more = len(f["people"]) - 3
        return ". ".join(parts) + "." + (f" And {more} more." if more > 0 else "")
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
        text = re.sub(r"<thinking>.*?</thinking>", "", " ".join(b.text for b in resp.content if b.type == "text"), flags=re.S)
        text = re.sub(r"</?\w+>", "", text).strip()  # other tags lose their brackets but keep their words: <b>500</b> -> 500
        return text if text and resp.stop_reason != "refusal" else fallback
    except Exception:
        log.exception("Claude answer failed")
        return fallback
