from sqlalchemy import inspect, text, Index
from .db import Base, Expense, Income

INDEXES = [Index("ix_expenses_user_date", Expense.user_id, Expense.date), Index("ix_income_user_date", Income.user_id, Income.date)]

def upgrade(bind):
    """Idempotent: creates what is missing and never deletes data."""
    Base.metadata.create_all(bind)
    have = {c["name"] for c in inspect(bind).get_columns("users")}
    for name, ddl in {"currency": "VARCHAR NOT NULL DEFAULT 'INR'", "token_version": "INTEGER NOT NULL DEFAULT 0"}.items():
        if name not in have: bind.execute(text(f"ALTER TABLE users ADD COLUMN {name} {ddl}"))
    for i in INDEXES: i.create(bind, checkfirst=True)
