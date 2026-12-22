"""Load the notebook's 15 records into a demo account. Safe to run twice."""
import datetime as dt, getpass
from sqlalchemy import select
from app.main import make_user
from app.db import Session, User, Category, Expense

ROWS = "F150 T80 S500 F200 E300 T100 F180 D400 S250 F120 T80 E200 F250 D300 S350".split()
NAMES = {"F": "Food", "T": "Travel", "S": "Shopping", "E": "Entertainment", "D": "Education"}
EMAIL = "demo@example.com"

def seed(s, password):
    if s.scalar(select(User).where(User.email == EMAIL)): return False
    u = make_user(s, "Demo", EMAIL, password)
    ids = {c.name: c.id for c in s.scalars(select(Category).where(Category.user_id == u.id))}
    s.add_all(Expense(user_id=u.id, category_id=ids[NAMES[r[0]]], title=NAMES[r[0]], date=dt.date(2026, 12, d),
                      amount=int(r[1:]), payment_method="Cash") for d, r in enumerate(ROWS, 1))
    s.commit(); return True

if __name__ == "__main__":
    with Session() as s:
        print("Demo data added" if seed(s, getpass.getpass("Demo password (8+ chars): ")) else "Demo account already exists")
