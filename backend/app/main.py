import os, calendar, time
from typing import Literal
import datetime as dt
from decimal import Decimal
import bcrypt, jwt
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select, func
from .migrate import upgrade
from .db import engine, Session, User, Category, Expense, Budget

SECRET = os.getenv("SECRET_KEY", "")
if len(SECRET) < 32: raise RuntimeError("Set SECRET_KEY (32+ characters) in .env")
DEFAULTS = "Food Travel Shopping Entertainment Education Healthcare Bills Rent Other".split()
with engine.begin() as conn: upgrade(conn)
app = FastAPI(title="SpendWise API", description="Take control of your money.")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_methods=["*"], allow_headers=["*"])
oauth = OAuth2PasswordBearer(tokenUrl="api/auth/login")

FAILS = {}

@app.middleware("http")
async def headers(request, call_next):
    r = await call_next(request)
    r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})
    return r

def db():
    with Session() as s: yield s

def hashed(p): return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

def current(token=Depends(oauth), s=Depends(db)):
    try: uid = int(jwt.decode(token, SECRET, algorithms=["HS256"])["sub"])
    except Exception: raise HTTPException(401, "Invalid or expired token")
    u = s.get(User, uid)
    if not u or jwt.decode(token, SECRET, algorithms=["HS256"]).get("v") != u.token_version: _fail(401, "Please log in again")
    return u

def _fail(code, msg): raise HTTPException(code, msg)

def password_ok(v):
    if not 8 <= len(v.encode()) <= 72: raise ValueError("Password must be 8 to 72 bytes")
    return v

class Register(BaseModel):
    name: str = Field(min_length=1)
    email: EmailStr
    password: str
    _p = field_validator("password")(password_ok)

class PasswordChange(BaseModel):
    old_password: str
    new_password: str
    _p = field_validator("new_password")(password_ok)

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)

class ExpenseIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    date: dt.date
    category_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    payment_method: str = Field(min_length=1)
    notes: str = ""

def out(e):
    return {"id": e.id, "title": e.title, "date": e.date, "category_id": e.category_id, "category": e.category.name,
            "amount": float(e.amount), "payment_method": e.payment_method, "notes": e.notes}

def make_user(s, name, email, password):
    u = User(name=name, email=email.lower(), password_hash=hashed(password))
    s.add(u); s.flush()
    s.add_all(Category(user_id=u.id, name=n) for n in DEFAULTS)
    s.commit(); return u

@app.post("/api/auth/register", status_code=201)
def register(d: Register, s=Depends(db)):
    if s.scalar(select(User).where(User.email == d.email.lower())): _fail(409, "Email already registered")
    u = make_user(s, d.name, d.email, d.password)
    return {"id": u.id, "email": u.email}

@app.post("/api/auth/login")
def login(f: OAuth2PasswordRequestForm = Depends(), s=Depends(db)):
    key, now = f.username.lower(), time.time()
    FAILS[key] = [t for t in FAILS.get(key, []) if now - t < 900]
    if len(FAILS[key]) >= 5: _fail(429, "Too many attempts. Try again in 15 minutes")
    u = s.scalar(select(User).where(User.email == key))
    if not u or not bcrypt.checkpw(f.password.encode()[:72], u.password_hash.encode()):
        FAILS[key].append(now); _fail(401, "Wrong email or password")
    FAILS.pop(key, None)
    exp = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=12)
    return {"access_token": jwt.encode({"sub": str(u.id), "v": u.token_version, "exp": exp}, SECRET, "HS256"), "token_type": "bearer"}

@app.get("/api/me")
def me(u=Depends(current)): return {"name": u.name, "email": u.email, "currency": u.currency}

class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    currency: Literal["INR", "USD", "EUR", "GBP"]
    password: str = ""

@app.put("/api/me")
def update_me(d: Profile, u=Depends(current), s=Depends(db)):
    row, email = s.get(User, u.id), d.email.lower()
    if email != row.email:
        if not bcrypt.checkpw(d.password.encode()[:72], row.password_hash.encode()): _fail(400, "Enter your current password to change email")
        if s.scalar(select(User).where(User.email == email)): _fail(409, "Email already registered")
        row.email = email; row.token_version += 1
    row.name, row.currency = d.name, d.currency; s.commit()
    return me(row)

@app.put("/api/me/password", status_code=204)
def change_password(d: PasswordChange, u=Depends(current), s=Depends(db)):
    if not bcrypt.checkpw(d.old_password.encode()[:72], u.password_hash.encode()): _fail(400, "Old password is wrong")
    row = s.get(User, u.id); row.password_hash = hashed(d.new_password); row.token_version += 1; s.commit()

def owned(s, model, id, u):
    row = s.get(model, id)
    return row if row and row.user_id == u.id else _fail(404, "Not found")

@app.get("/api/categories")
def categories(u=Depends(current), s=Depends(db)):
    return [{"id": c.id, "name": c.name} for c in s.scalars(select(Category).where(Category.user_id == u.id))]

@app.post("/api/categories", status_code=201)
def add_category(d: CategoryIn, u=Depends(current), s=Depends(db)):
    name = d.name.strip() or _fail(422, "Name required")
    if s.scalar(select(Category).where(Category.user_id == u.id, func.lower(Category.name) == name.lower())): _fail(409, "Category exists")
    c = Category(user_id=u.id, name=name); s.add(c); s.commit()
    return {"id": c.id, "name": c.name}

@app.put("/api/categories/{id}")
def edit_category(id: int, d: CategoryIn, u=Depends(current), s=Depends(db)):
    c, name = owned(s, Category, id, u), d.name.strip() or _fail(422, "Name required")
    if s.scalar(select(Category).where(Category.user_id == u.id, Category.id != id, func.lower(Category.name) == name.lower())): _fail(409, "Category exists")
    c.name = name; s.commit()
    return {"id": c.id, "name": c.name}

@app.delete("/api/categories/{id}", status_code=204)
def delete_category(id: int, u=Depends(current), s=Depends(db)):
    c = owned(s, Category, id, u)
    if s.scalar(select(Expense.id).where(Expense.category_id == id).limit(1)): _fail(409, "Category is in use")
    s.execute(Budget.__table__.delete().where(Budget.category_id == id)); s.delete(c); s.commit()

@app.get("/api/expenses")
def list_expenses(u=Depends(current), s=Depends(db), search: str = "", category_id: int | None = None,
                  start: dt.date | None = None, end: dt.date | None = None,
                  sort: str = Query("date", pattern="^(date|amount)$"), order: str = Query("desc", pattern="^(asc|desc)$"),
                  page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
    q = select(Expense).where(Expense.user_id == u.id)
    if search: q = q.where(Expense.title.icontains(search, autoescape=True))
    if category_id: q = q.where(Expense.category_id == category_id)
    if start: q = q.where(Expense.date >= start)
    if end: q = q.where(Expense.date <= end)
    total = s.scalar(select(func.count()).select_from(q.subquery()))
    col = getattr(Expense, sort)
    rows = s.scalars(q.order_by(getattr(col, order)(), Expense.id).offset((page-1)*size).limit(size))
    return {"total": total, "items": [out(e) for e in rows]}

@app.get("/api/expenses/{id}")
def get_expense(id: int, u=Depends(current), s=Depends(db)): return out(owned(s, Expense, id, u))

@app.post("/api/expenses", status_code=201)
def add_expense(d: ExpenseIn, u=Depends(current), s=Depends(db)):
    owned(s, Category, d.category_id, u)
    e = Expense(user_id=u.id, **d.model_dump()); s.add(e); s.commit(); s.refresh(e)
    return out(e)

@app.put("/api/expenses/{id}")
def edit_expense(id: int, d: ExpenseIn, u=Depends(current), s=Depends(db)):
    e = owned(s, Expense, id, u); owned(s, Category, d.category_id, u)
    for k, v in d.model_dump().items(): setattr(e, k, v)
    s.commit(); s.refresh(e); return out(e)

@app.delete("/api/expenses/{id}", status_code=204)
def delete_expense(id: int, u=Depends(current), s=Depends(db)):
    s.delete(owned(s, Expense, id, u)); s.commit()

def month_rows(s, u, y, m):
    last = calendar.monthrange(y, m)[1]
    return list(s.scalars(select(Expense).where(Expense.user_id == u.id, Expense.date.between(dt.date(y, m, 1), dt.date(y, m, last))))), last

@app.get("/api/reports/monthly")
def monthly(year: int = Query(ge=1901, le=9999), month: int = Query(ge=1, le=12), u=Depends(current), s=Depends(db)):
    rows, days = month_rows(s, u, year, month)
    prev, _ = month_rows(s, u, *((year, month-1) if month > 1 else (year-1, 12)))
    cats = {}
    for e in rows: cats[e.category.name] = cats.get(e.category.name, 0) + e.amount
    total, before = sum(cats.values(), Decimal(0)), sum((e.amount for e in prev), Decimal(0))
    top = max(cats, key=cats.get) if cats else None
    return {"transactions": len(rows), "total": float(total), "by_category": {k: float(v) for k, v in cats.items()},
            "highest_category": top, "highest_amount": float(cats.get(top, 0)),
            "average_daily": round(float(total) / days, 2), "previous_total": float(before),
            "change": float(total - before)}

from .finance import router
app.include_router(router)
