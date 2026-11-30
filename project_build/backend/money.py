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
    if min(len(s1), len(s2)) >= 3 and (s1 in s2 or s2 in s1):  # "a" is inside most names; it isn't a match
        return 0.85
    b1 = {s1[i:i + 2] for i in range(len(s1) - 1)}
    b2 = {s2[i:i + 2] for i in range(len(s2) - 1)}
    total = len(b1) + len(b2)
    return 2.0 * len(b1 & b2) / total if total else 0.0  # two different 1-letter names have no pairs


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
