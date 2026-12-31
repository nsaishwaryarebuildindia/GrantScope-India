# AI-Powered CSR & Grant Opportunity Intelligence Platform

A modern, production-oriented full-stack platform for discovering, verifying, and publishing CSR funding opportunities, NGO & foundation grants, government schemes, tenders, RFPs, and calls for proposals in India.

> **Placeholder Brand:** `GrantScope India` (configurable via environment variables).
> **Data Integrity:** Zero hardcoded or fabricated funding opportunities. All statistics and listings come strictly from PostgreSQL. Unknown fields remain `null` and display as `"Not specified"`.

---

## Current Status

**Stage 1 (Backend Foundation) Complete.** FastAPI REST API, SQLAlchemy 2.0 ORM models for all 11 required tables, Alembic initial migration, idempotent category/sector seed script, automation module interfaces (A–J), and pytest test suite are implemented. See [PROJECT_PLAN.md](./PROJECT_PLAN.md) for the complete technical specification, database schema, API endpoints, and 7-stage roadmap.

---

## Tech Stack

- **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS
- **Backend:** Python, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2
- **Database:** PostgreSQL (Supabase-compatible)
- **AI (Stage 5):** Configurable AI provider interface with Google Gemini
- **Automation (Stage 4–6):** Independent Python workers (RSS/Atom, BeautifulSoup, PDF extraction, Playwright for permitted public pages)

---

## Prerequisites

- **Python** 3.11+ (verified: `3.13.12`)
- **Node.js** 20+ and **npm** (verified: Node `v22.23.2`, npm `10.9.8`)
- **Git** (verified: `2.47.1.windows.1`)
- **PostgreSQL** 15+ or a managed Supabase PostgreSQL instance

---

## Setup Instructions

### 1. Environment Variables

Copy `.env.example` to `.env` and replace placeholder values with real credentials (never commit `.env` to Git):

```powershell
Copy-Item .env.example .env
```

Never expose `GEMINI_API_KEY`, `DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, or `SECRET_KEY` in frontend code.

### 2. Backend Setup (Stage 1)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Configure `DATABASE_URL` in your environment (or copy `.env.example` to `.env` and fill in your PostgreSQL/Supabase credentials). Then run migrations, seed taxonomy data (10 categories + core sectors only — zero fake opportunities), and start the API server:

```powershell
# Run Alembic migrations (PostgreSQL or SQLite)
alembic upgrade head

# Seed the 10 primary categories and development sectors (idempotent)
python -m app.seed

# Start FastAPI server
uvicorn app.main:app --reload --port 8000
```

Run automated tests:

```powershell
pytest -v
```

API documentation will be available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health check: `http://localhost:8000/health` and `http://localhost:8000/api/v1/health`

> **Quick local check without PostgreSQL:** In PowerShell, you can temporarily set `$env:DATABASE_URL="sqlite:///./local_dev.db"` before running `alembic upgrade head`, `python -m app.seed`, and `uvicorn app.main:app --reload --port 8000`.

#### Creating an Admin User (Secure CLI — No Default Password)

Set a strong `SECRET_KEY` environment variable (at least 16 random characters), then run:

```powershell
python -m app.create_admin --email admin@your-org.org --full-name "Your Name" --role super_admin
```

The command securely prompts for a password (minimum 12 characters) without echoing or storing plaintext credentials. Once created, sign in at `http://localhost:3000/admin/login`.

### 3. Frontend Setup (Stage 2)

```powershell
cd frontend
npm install
npm run dev
```

Frontend will be available at `http://localhost:3000`.

---

## Primary Opportunity Categories

1. CSR Funding
2. Government Grants & Schemes
3. NGO & Foundation Grants
4. Skill Development & Education
5. Environment & Sustainability
6. Rural Development & Livelihood
7. Women Empowerment
8. Coffee Board
9. Spices Board
10. Plantation Boards

---

## Security & Compliance

- Zero fake API keys or hardcoded credentials.
- Automation modules respect `robots.txt`, site terms, and rate limits.
- No CAPTCHA bypassing, authentication bypassing, or unauthorized LinkedIn scraping.
- Default publishing workflow requires human admin approval before publication.
