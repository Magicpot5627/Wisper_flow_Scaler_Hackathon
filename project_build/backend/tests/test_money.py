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
    assert money.similarity("A", "B") == 0.0
    assert money.match_name("A", ["B"]) == ("new", "A")


def test_match_name():
    names = ["Ravi", "Ravindra", "Meena"]
    assert money.match_name("Ravi", names) == ("match", "Ravi")
    assert money.match_name("Ravi ji", names) == ("match", "Ravi")
    assert money.match_name("Ravee", names) == ("match", "Ravi")
    assert money.match_name("Ravin", names) == ("ambiguous", ["Ravi", "Ravindra"])
    assert money.match_name("Arjun", names) == ("new", "Arjun")
    assert money.match_name("Arjun", []) == ("new", "Arjun")
