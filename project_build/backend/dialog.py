"""One voice turn's logic without audio or HTTP: yes/no words, merging parsed fields into the draft,
filling defaults, matching the person, and finding what's still missing."""
from decimal import Decimal, InvalidOperation

import money
from understand import CATEGORIES

YES = {"yes", "yeah", "yep", "ok", "okay", "sure", "correct", "right", "save", "haan", "han", "haa", "ha", "ji",
       "theek", "sahi", "हाँ", "हां", "जी", "ठीक", "सही", "avunu", "sare", "అవును", "సరే", "aamaa", "aama", "sari",
       "ஆமா", "ஆமாம்", "சரி", "athe", "shari", "sheri", "അതെ", "ശരി", "ഉവ്വ്",
       "haudu", "howdu", "aaytu", "ಹೌದು", "ಸರಿ", "ಆಯ್ತು"}
NO = {"no", "nope", "not", "wrong", "nahi", "nahin", "na", "galat", "नहीं", "ना", "गलत", "vaddu", "kaadu", "ledu",
      "వద్దు", "కాదు", "లేదు", "illa", "illai", "venda", "இல்லை", "வேண்டாம்", "alla", "വേണ്ട", "ഇല്ല", "അല്ല",
      "beda", "ಬೇಡ", "ಇಲ್ಲ", "ಅಲ್ಲ"}
YES_PHRASES = ("no problem", "no issue", "no worries")  # Indian English: these mean yes
FIELDS = ("amount", "item", "category", "shop", "person", "paid_by", "split", "direction")
TEXT_LIMITS = {"item": 60, "shop": 60, "person": 50}  # the save endpoints' max lengths, so a confirmed draft can always save
MAX_AMOUNT = Decimal("100000000")


def quick_yes_no(text: str):
    """Answer a yes/no reply from a word list, so the common case needs no Claude call. None = unclear."""
    if any(ch.isdigit() for ch in text):
        return None  # "yes, 500" is a correction, not a plain yes
    if any(phrase in text.lower() for phrase in YES_PHRASES):
        return "yes"
    words = [w.strip(".,!?।\"'") for w in text.lower().split()]
    words = [w for w in words if w]
    if len(words) > 3:
        return None
    tokens = set(words)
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
        return str(amount) if amount.is_finite() and 0 < amount <= MAX_AMOUNT else None
    except (InvalidOperation, ValueError):
        return None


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
    d = {k: v for k, v in draft.items() if v is None or isinstance(v, (str, bool))}  # the phone sends this back; drop junk types
    raw = draft.get("amount")
    d["amount"] = _clean_amount(raw) if isinstance(raw, (str, int, float)) and not isinstance(raw, bool) and raw != "" else None
    for field, limit in TEXT_LIMITS.items():
        value = d.get(field)
        d[field] = (value.strip()[:limit] or None) if isinstance(value, str) else None
    choices = []
    if d.get("person") and not d.get("person_ok"):
        kind, value = money.match_name(d["person"], people)
        if kind == "ambiguous":
            choices = value
        else:
            d["person"], d["person_ok"] = value, True
    if d.get("paid_by") not in ("me", "them"):  # the phone sends the draft back: only known values survive
        d["paid_by"] = None
    if d.get("direction") not in ("they_paid_me", "i_paid_them"):
        d["direction"] = None
    if d.get("category") not in CATEGORIES:
        d["category"] = None
    if d.get("kind") == "settlement":
        missing = [f for f in ("person", "amount", "direction") if not d.get(f)]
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
