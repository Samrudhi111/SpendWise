import os, tempfile
os.environ["SECRET_KEY"] = "t" * 40
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
from fastapi.testclient import TestClient
from app.main import app
from app.db import Session
from seed import seed
c = TestClient(app)

def auth(email, password="password123"):
    r = c.post("/api/auth/login", data={"username": email, "password": password})
    return {"Authorization": "Bearer " + r.json()["access_token"]}

def test_flow():
    with Session() as s:
        assert seed(s, "password123") and not seed(s, "password123")
    h = auth("demo@example.com")
    r = c.get("/api/reports/monthly?year=2026&month=12", headers=h).json()
    assert (r["transactions"], r["total"], r["highest_category"], r["highest_amount"]) == (15, 3460, "Shopping", 1100)
    assert r["average_daily"] == 111.61
    cat = c.get("/api/categories", headers=h).json()[0]["id"]
    body = {"title": "Lunch", "date": "2026-12-23", "category_id": cat, "amount": 150, "payment_method": "UPI"}
    e = c.post("/api/expenses", json=body, headers=h).json()
    url = f"/api/expenses/{e['id']}"
    assert c.put(url, json=body | {"amount": 175}, headers=h).json()["amount"] == 175
    assert c.post("/api/expenses", json=body | {"amount": 0}, headers=h).status_code == 422
    assert c.post("/api/auth/register", json={"name": "B", "email": "b@example.com", "password": "password123"}).status_code == 201
    other = auth("b@example.com")
    assert c.get(url, headers=other).status_code == 404
    assert c.post("/api/expenses", json=body, headers=other).status_code == 404
    assert c.delete(url, headers=h).status_code == 204
    assert c.get("/api/expenses").status_code == 401
