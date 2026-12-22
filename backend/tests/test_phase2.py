from test_api import c, auth

def test_finance():
    c.post("/api/auth/register", json={"name": "P", "email": "p@example.com", "password": "password123"})
    h = auth("p@example.com")
    cat = c.get("/api/categories", headers=h).json()[0]["id"]
    i = c.post("/api/income", headers=h, json={"source": "Salary", "date": "2026-12-01", "amount": 1000}).json()
    assert c.put(f"/api/income/{i['id']}", headers=h, json=i | {"amount": 2000}).json()["amount"] == 2000
    for category in (None, cat):
        c.put("/api/budgets", headers=h, json={"year": 2026, "month": 12, "category_id": category, "amount": 1000})
    body = {"title": "=x", "date": "2026-12-05", "category_id": cat, "amount": 800, "payment_method": "UPI"}
    e = c.post("/api/expenses", headers=h, json=body).json()
    q = "?year=2026&month=12"
    assert [a["status"] for a in c.get("/api/alerts" + q, headers=h).json()] == ["warning"] * 2
    c.put(f"/api/expenses/{e['id']}", headers=h, json=body | {"amount": 1200})
    assert c.get("/api/budgets" + q, headers=h).json()[0]["remaining"] == -200
    d = c.get("/api/dashboard?period=custom&start=2026-12-01&end=2026-12-10", headers=h).json()
    assert (d["available_balance"], d["total_expenses"], d["average_daily"]) == (800, 1200, 120)
    assert c.get("/api/reports/weekly?date=2026-12-05", headers=h).json()["total_expenses"] == 1200
    assert c.get("/api/reports/yearly?year=2026", headers=h).json()["by_month"] == {"12": 1200}
    data = c.get("/api/csv/export", headers=h).content
    up = lambda content: c.post("/api/csv/import", headers=h, files={"file": ("a.csv", content)}).json()
    assert up(data)["duplicates_skipped"] == 1
    r = up(b"Date,Category,Amount\n2026-12-06,Pets,50\nbad,Food,-1\n")
    assert r["imported"] == 1 and r["errors"][0]["row"] == 3
    c.delete(f"/api/expenses/{e['id']}", headers=h)
    assert c.get("/api/alerts" + q, headers=h).json() == []
    other = auth("demo@example.com")
    assert c.delete(f"/api/income/{i['id']}", headers=other).status_code == 404
    assert c.get("/api/budgets" + q, headers=other).json() == []
