import csv, io, datetime as dt
from collections import Counter
from decimal import Decimal
from fastapi import APIRouter, Depends, Query, Response, UploadFile
from fpdf import FPDF
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from .db import Expense, Income, Budget, Category
from .main import monthly, current, db, owned, out, list_expenses, ExpenseIn, _fail

router = APIRouter(prefix="/api")

class IncomeIn(BaseModel):
    source: str = Field(min_length=1, max_length=60)
    date: dt.date
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    notes: str = ""

class BudgetIn(BaseModel):
    year: int = Field(ge=1900, le=9999)
    month: int = Field(ge=1, le=12)
    category_id: int | None = None
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

def inc(i): return {"id": i.id, "source": i.source, "date": i.date, "amount": float(i.amount), "notes": i.notes}

def rows(s, model, u, start=None, end=None):
    q = select(model).where(model.user_id == u.id)
    if start: q = q.where(model.date >= start)
    if end: q = q.where(model.date <= end)
    return list(s.scalars(q.order_by(model.date.desc(), model.id.desc())))

def total(items): return float(sum((x.amount for x in items), Decimal(0)))

def grouped(items, key):
    result = {}
    for x in items: result[key(x)] = result.get(key(x), Decimal(0)) + x.amount
    return {k: float(v) for k, v in sorted(result.items())}

@router.get("/income")
def list_income(source: str = "", start: dt.date | None = None, end: dt.date | None = None, u=Depends(current), s=Depends(db)):
    return [inc(i) for i in rows(s, Income, u, start, end) if not source or i.source.lower() == source.lower()]

@router.post("/income", status_code=201)
def add_income(d: IncomeIn, u=Depends(current), s=Depends(db)):
    i = Income(user_id=u.id, **d.model_dump()); s.add(i); s.commit(); return inc(i)

@router.put("/income/{id}")
def edit_income(id: int, d: IncomeIn, u=Depends(current), s=Depends(db)):
    i = owned(s, Income, id, u)
    for k, v in d.model_dump().items(): setattr(i, k, v)
    s.commit(); return inc(i)

@router.delete("/income/{id}", status_code=204)
def delete_income(id: int, u=Depends(current), s=Depends(db)):
    s.delete(owned(s, Income, id, u)); s.commit()

def usage(s, u, year, month):
    spent = [e for e in rows(s, Expense, u) if (e.date.year, e.date.month) == (year, month)]
    result = []
    for b in s.scalars(select(Budget).where(Budget.user_id == u.id, Budget.year == year, Budget.month == month)):
        used = sum((e.amount for e in spent if b.category_id in (None, e.category_id)), Decimal(0))
        name = s.get(Category, b.category_id).name if b.category_id else "Overall"
        status = "exceeded" if used > b.amount else "warning" if used >= b.amount * Decimal("0.8") else "ok"
        result.append({"id": b.id, "category_id": b.category_id, "name": name, "amount": float(b.amount), "spent": float(used),
                       "remaining": float(b.amount - used), "percent": round(float(used / b.amount * 100), 1), "status": status})
    return result

@router.get("/budgets")
def budgets(year: int, month: int = Query(ge=1, le=12), u=Depends(current), s=Depends(db)):
    return usage(s, u, year, month)

@router.put("/budgets")
def set_budget(d: BudgetIn, u=Depends(current), s=Depends(db)):
    """Creates the budget, or replaces the amount if one already exists."""
    if d.category_id is not None: owned(s, Category, d.category_id, u)
    b = s.scalar(select(Budget).where(Budget.user_id == u.id, Budget.year == d.year, Budget.month == d.month,
                                      Budget.category_id == d.category_id))
    if b: b.amount = d.amount
    else:
        b = Budget(user_id=u.id, **d.model_dump()); s.add(b)
    s.commit(); return {"id": b.id, **d.model_dump(mode="json")}

@router.delete("/budgets/{id}", status_code=204)
def delete_budget(id: int, u=Depends(current), s=Depends(db)):
    s.delete(owned(s, Budget, id, u)); s.commit()

@router.get("/alerts")
def alerts(year: int, month: int = Query(ge=1, le=12), u=Depends(current), s=Depends(db)):
    return [b for b in usage(s, u, year, month) if b["status"] != "ok"]

def summary(s, u, start, end):
    ex, income = rows(s, Expense, u, start, end), rows(s, Income, u, start, end)
    cats = grouped(ex, lambda e: e.category.name)
    spent = total(ex)
    return {"start": start, "end": end, "transactions": len(ex), "total_expenses": spent, "total_income": total(income),
            "by_category": cats, "highest_category": max(cats, key=cats.get) if cats else None,
            "average_daily": round(spent / ((end - start).days + 1), 2)}

@router.get("/dashboard")
def dashboard(period: str = Query("month", pattern="^(today|week|month|year|custom)$"),
              start: dt.date | None = None, end: dt.date | None = None, u=Depends(current), s=Depends(db)):
    today = dt.date.today()
    if period == "custom":
        if not start or not end or start > end: _fail(422, "Custom range needs a valid start and end")
    else:
        start = {"today": today, "week": today - dt.timedelta(today.weekday()),
                 "month": today.replace(day=1), "year": today.replace(month=1, day=1)}[period]
        end = today
    ex, income = rows(s, Expense, u), rows(s, Income, u)
    ym = lambda x: x.date.strftime("%Y-%m")
    month_budgets = usage(s, u, end.year, end.month)
    overall = next((b for b in month_budgets if b["category_id"] is None), None)
    return {**summary(s, u, start, end), "available_balance": round(total(income) - total(ex), 2),
            "monthly_expenses": total([e for e in ex if ym(e) == end.strftime("%Y-%m")]),
            "monthly_budget": overall and overall["amount"], "remaining_budget": overall and overall["remaining"],
            "expense_trend": grouped(ex, ym), "income_trend": grouped(income, ym),
            "recent": [out(e) for e in ex[:5]]}

@router.get("/reports/weekly")
def weekly(date: dt.date, u=Depends(current), s=Depends(db)):
    start = date - dt.timedelta(date.weekday())
    return summary(s, u, start, start + dt.timedelta(6))

@router.get("/reports/yearly")
def yearly(year: int = Query(ge=1900, le=9999), u=Depends(current), s=Depends(db)):
    start, end = dt.date(year, 1, 1), dt.date(year, 12, 31)
    return {**summary(s, u, start, end), "by_month": grouped(rows(s, Expense, u, start, end), lambda e: e.date.month)}

HEAD = ["Date", "Category", "Description", "Amount", "Payment Method", "Notes"]
def safe(v): return "'" + v if v.startswith(("=", "+", "-", "@")) else v  # stop spreadsheet formulas

@router.get("/csv/export")
def export_csv(search: str = "", category_id: int | None = None, start: dt.date | None = None, end: dt.date | None = None,
               u=Depends(current), s=Depends(db)):
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(HEAD)
    for e in list_expenses(u, s, search, category_id, start, end, "date", "asc", 1, 10**9)["items"]:
        w.writerow([e["date"], safe(e["category"]), safe(e["title"]), e["amount"], safe(e["payment_method"]), safe(e["notes"])])
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=expenses.csv"})

@router.post("/csv/import")
def import_csv(file: UploadFile, u=Depends(current), s=Depends(db)):
    raw = file.file.read(2_000_001)
    if len(raw) > 2_000_000: _fail(413, "File is larger than 2 MB")
    try: reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    except UnicodeDecodeError: _fail(400, "File must be UTF-8 CSV")
    if not {"Date", "Category", "Amount"} <= set(reader.fieldnames or []): _fail(400, "Need Date, Category and Amount columns")
    cats = {c.name.lower(): c for c in s.scalars(select(Category).where(Category.user_id == u.id))}
    key = lambda d, c, t, a, p: (d, c, t, a, p)
    existing = Counter(key(e.date, e.category_id, e.title, e.amount, e.payment_method) for e in rows(s, Expense, u))
    added, skipped, errors = 0, 0, []
    for line, r in enumerate(reader, 2):
        if line > 5001: _fail(413, "Limit is 5000 rows per file")
        get = lambda k: (r.get(k) or "").strip().removeprefix("'")
        try:
            name = get("Category")
            if not 1 <= len(name) <= 40: raise ValueError("Category must be 1 to 40 characters")
            d = ExpenseIn(title=get("Description") or name, date=get("Date").removesuffix(" 00:00:00"), category_id=0,
                          amount=get("Amount"), payment_method=get("Payment Method") or "Cash", notes=get("Notes"))
        except (ValueError, ValidationError) as ex:
            msg = "; ".join(f"{x['loc'][0]}: {x['msg']}" for x in ex.errors()) if isinstance(ex, ValidationError) else str(ex)
            errors.append({"row": line, "error": msg}); continue
        c = cats.get(name.lower())
        if not c:
            c = cats[name.lower()] = Category(user_id=u.id, name=name); s.add(c); s.flush()
        k = key(d.date, c.id, d.title, d.amount, d.payment_method)
        if existing[k]: existing[k] -= 1; skipped += 1; continue
        s.add(Expense(user_id=u.id, **(d.model_dump() | {"category_id": c.id}))); added += 1
    s.commit()
    return {"imported": added, "duplicates_skipped": skipped, "errors": errors}

@router.get("/reports/pdf")
def pdf(type: str = Query(pattern="^(weekly|monthly|yearly)$"), date: dt.date | None = None,
        year: int = Query(dt.date.today().year, ge=1901, le=9999), month: int = Query(1, ge=1, le=12), u=Depends(current), s=Depends(db)):
    if type == "weekly": d, title = weekly(date or dt.date.today(), u, s), f"Week of {date or dt.date.today()}"
    elif type == "yearly": d, title = yearly(year, u, s), str(year)
    else: d, title = monthly(year, month, u, s), f"{year}-{month:02d}"
    amount = lambda v: f"{u.currency} {v:,.2f}"
    lines = [f"Transactions: {d['transactions']}", f"Total spent: {amount(d.get('total', d.get('total_expenses')))}",
             f"Highest category: {d['highest_category'] or 'None'}", f"Average per day: {amount(d['average_daily'])}"]
    if "change" in d: lines.append(f"Change from previous month: {amount(d['change'])}")
    lines += ["", "By category:"] + [f"{k}: {amount(v)}" for k, v in d["by_category"].items()]
    doc = FPDF(); doc.add_page()
    for i, line in enumerate(["SpendWise", "Take control of your money.", "", f"{type.title()} expense report - {title}"] + lines):
        doc.set_font("Helvetica", "B" if i in (0, 3) else "", 20 if i == 0 else 13 if i == 3 else 11)
        doc.set_text_color(*((79, 70, 229) if i == 0 else (30, 41, 59)))
        doc.cell(0, 8, line.encode("latin-1", "replace").decode("latin-1"), new_x="LMARGIN", new_y="NEXT")
    return Response(bytes(doc.output()), media_type="application/pdf")
