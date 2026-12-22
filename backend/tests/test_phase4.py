from test_api import c, auth

def test_account_and_reports():
    c.post("/api/auth/register", json={"name": "Q", "email": "q@example.com", "password": "password123"})
    h = auth("q@example.com")
    cat = c.get("/api/categories", headers=h).json()[0]["id"]
    assert c.put(f"/api/categories/{cat}", headers=h, json={"name": "Meals"}).json()["name"] == "Meals"
    for d, amount in (("2026-11-10", 100), ("2026-12-10", 250)):
        c.post("/api/expenses", headers=h, json={"title": "a", "date": d, "category_id": cat, "amount": amount, "payment_method": "UPI"})
    r = c.get("/api/reports/monthly?year=2026&month=12", headers=h).json()
    assert (r["total"], r["previous_total"], r["change"]) == (250, 100, 150)
    assert c.get("/api/reports/pdf?type=monthly&year=2026&month=12", headers=h).content.startswith(b"%PDF")
    p = {"name": "New", "email": "q2@example.com", "currency": "USD"}
    assert c.put("/api/me", headers=h, json=p).status_code == 400
    assert c.put("/api/me", headers=h, json=p | {"password": "password123"}).json()["currency"] == "USD"
    assert c.get("/api/me", headers=h).status_code == 401
    for _ in range(5): c.post("/api/auth/login", data={"username": "z@example.com", "password": "x"})
    assert c.post("/api/auth/login", data={"username": "z@example.com", "password": "x"}).status_code == 429

def test_password_change():
    c.post("/api/auth/register", json={"name": "W", "email": "w@example.com", "password": "password123"})
    h = auth("w@example.com")
    body = {"old_password": "password123", "new_password": "newpassword456"}
    assert c.put("/api/me/password", headers=h, json=body).status_code == 204
    assert c.get("/api/me", headers=h).status_code == 401
    assert c.get("/api/me", headers=auth("w@example.com", "newpassword456")).status_code == 200
