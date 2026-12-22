<img src="frontend/public/logo.svg" alt="SpendWise" width="260">

# SpendWise
**Take control of your money.**

Personal Finance Management System: track expenses, manage income, create budgets and understand your spending patterns.

## Features
Accounts and profile; expense, income and category management; overall and category budgets with 80% and exceeded alerts; dashboard charts; weekly, monthly and yearly reports (PDF/CSV); CSV import/export; currency symbol setting; light and dark mode.

## Technologies and architecture
React, Vite, Tailwind, React Router, Recharts, Lucide, Axios → REST + JWT → FastAPI, Pydantic, SQLAlchemy, Alembic → SQLite (local) or PostgreSQL (production).

## Folders
    backend/app          main.py (auth, expenses), finance.py (income, budgets, reports, CSV), db.py, migrate.py
    backend/migrations   Alembic
    backend/tests        pytest
    frontend/src         App.jsx (layout, routes), pages.jsx, lib.jsx (API, components)

## Local setup (Python 3.10+, Node 20.19+ or 22.12+)
    cp .env.example .env              # set SECRET_KEY: python -c "import secrets;print(secrets.token_hex(32))"
    cd backend
    python -m venv .venv
    source .venv/bin/activate         # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    alembic upgrade head
    python seed.py                    # optional demo data, never duplicated
    uvicorn app.main:app --reload
Second terminal:

    cd frontend
    npm install
    npm run dev                       # http://localhost:5173

## Configuration
| Variable | Where | Meaning |
|---|---|---|
| SECRET_KEY | backend | 32+ random characters |
| DATABASE_URL | backend | default `sqlite:///./expenses.db`; PostgreSQL URL in production |
| CORS_ORIGINS | backend | comma-separated frontend origins, no trailing slash |
| VITE_API_URL | frontend | backend URL ending in `/api`, read at build time |

Back up `backend/expenses.db` before upgrading. Upgrading only adds tables, columns and indexes.

## Testing
    cd backend && python -m pytest

## Deployment
1. Push the project to GitHub (`.env` and databases are ignored).
2. **Database:** create a PostgreSQL database on Render and copy its internal URL.
3. **Backend:** Render → New → Blueprint → choose the repo (`render.yaml`). Set DATABASE_URL to that URL and CORS_ORIGINS to your Vercel URL (use a placeholder first). Migrations run on every start.
4. **Frontend:** Vercel → Add New Project → root directory `frontend`, preset Vite, build `npm run build`, output `dist`. Set VITE_API_URL to `https://<your-service>.onrender.com/api`. Or run `npx vercel --prod` inside `frontend`.
5. Put the real Vercel URL in CORS_ORIGINS and redeploy the backend.

A new production database starts empty; SQLite data is not copied to PostgreSQL automatically.

### Troubleshooting
- "Cannot reach the server": check VITE_API_URL (redeploy the frontend after changing it) and CORS_ORIGINS.
- Backend exits at start: SECRET_KEY is missing or short, or DATABASE_URL is wrong.
- First request is slow: a sleeping free-tier service is waking up.
- 404 on page refresh: check that `frontend/vercel.json` was deployed.

## Security notes and limitations
bcrypt passwords, 12-hour tokens revoked on password or email change, per-user data checks, login rate limit (in memory, per server process), upload limits. The token is held in browser storage, so it is exposed if a script injection ever occurs. There is no password reset or email verification.

## Screenshots
![Login](docs/login.png)
![Dashboard](docs/dashboard.png)
![Dark mode on mobile](docs/mobile-dark.png)
