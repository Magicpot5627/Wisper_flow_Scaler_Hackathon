"""Fill the MAIN database with three months of realistic demo data.
Run from project_build/backend:  .venv\\Scripts\\python seed.py"""
import random
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

import money
import questions
from db import SessionLocal
from main import hash_token  # importing main also creates the tables
from models import Expense, Person, Settlement, User


def seed() -> None:
    rng = random.Random(42)
    today = date.today()
    start = questions.add_months(questions.month_start(today), -3)
    token = secrets.token_urlsafe(32)
    with SessionLocal() as db:
        user = User(token_hash=hash_token(token), name="Demo", language="en-IN", reminder_day=1)
        db.add(user)
        db.flush()
        people = {n: Person(user_id=user.id, name=n) for n in ("Ravi", "Meena", "Arjun")}
        db.add_all(people.values())
        db.flush()

        def add(day, amount, category, item, shop=None, person=None, paid_by="me", split="none", hour=10):
            amount = Decimal(amount).quantize(money.CENT)
            split = split if person else "none"
            db.add(Expense(user_id=user.id, amount=amount,
                           my_share=money.my_share(amount, person is not None, paid_by, split),
                           category=category, item=item, shop=shop,
                           person_id=people[person].id if person else None,
                           paid_by=paid_by if person else "me", split=split,
                           spent_at=datetime(day.year, day.month, day.day, hour, rng.randint(0, 59)),
                           input_method="voice"))

        day = start
        while day <= today:
            if day.weekday() == 5:
                add(day, rng.randint(800, 1500), "food", "groceries", "City Mart", hour=11)
            if day.weekday() in (1, 4):
                add(day, rng.randint(100, 400), "food", "vegetables", "Lakshmi Kirana", hour=9)
            if day.weekday() in (0, 2, 3):
                add(day, rng.choice([40, 60, 80, 120]), "travel", "auto", hour=8)
            if day.weekday() == 6:
                add(day, rng.choice([20, 30, 40]), "travel", "bus", hour=17)
            if day.day == 5:
                add(day, rng.randint(1200, 1800), "bills", "electricity bill")
                add(day, 299, "bills", "phone recharge")
            if day.day in (8, 22):
                add(day, rng.randint(200, 600), "health", "medicines", "Apollo Pharmacy", hour=18)
            if day.day == 15:
                add(day, rng.randint(500, 2500), "shopping", "clothes", "Big Bazaar", hour=16)
            day += timedelta(days=1)

        # Open balances for the demo: you owe Ravi 450, Meena owes you 250, Arjun is settled up.
        recent = today - timedelta(days=3)
        add(recent, 900, "food", "groceries", "City Mart", person="Ravi", paid_by="them", split="equal")
        add(recent, 500, "food", "vegetables", person="Meena", split="equal")
        add(recent - timedelta(days=10), 1200, "health", "medicine", person="Arjun", split="full")
        db.add(Settlement(user_id=user.id, person_id=people["Arjun"].id, amount=Decimal("1200.00"),
                          direction="they_paid_me", settled_at=datetime(recent.year, recent.month, recent.day, 19),
                          input_method="voice"))
        db.commit()
        print("Balances:", [(b["name"], str(b["balance"])) for b in questions.balances(db, user.id)])
        print("This month:", questions.spend_total(db, user.id, questions.month_start(today), today))
    print(f"\nOpen http://localhost:5173/#token={token}")


if __name__ == "__main__":
    seed()
