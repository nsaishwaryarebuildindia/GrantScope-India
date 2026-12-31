# DEPLOYMENT.md — GrantScope India Production Readiness Guide

This guide documents database setup, migrations, rollbacks, backups, environment variables, security checks, and pre-launch steps. **Never commit real credentials or `.env` files to Git.**

---

## 1. Environment Variables

Copy `.env.example` to your platform's secret manager (or `.env` on a secured host).

### Required Backend Secrets
| Variable | Purpose | Requirement |
|---|---|---|
| `DATABASE_URL` | PostgreSQL / Supabase connection URI (`postgresql+psycopg://...`) | Required in production |
| `SECRET_KEY` | HS256 JWT signing key | Random string, **>= 32 chars** recommended (min 16 enforced) |
| `ENVIRONMENT` | Controls cookie `Secure` flag (`production` enables HTTPS-only cookies) | Set to `production` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | Exact HTTPS domain(s), no wildcards |

### Optional / Integration Variables
| Variable | Default | Notes |
|---|---|---|
| `AI_PROVIDER` | `gemini` | Falls back to `MockAIProvider` when `GEMINI_API_KEY` is blank |
| `GEMINI_API_KEY` | *(blank)* | Backend/worker only; enables `GeminiAIProvider` |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name |
| `SCHEDULER_ENABLED` | `false` | Set `true` on **one** backend instance only (use a dedicated worker in multi-replica deploys) |
| `SCHEDULER_INTERVAL_SECONDS` | `300` | Interval between due-source scans |
| `RATE_LIMIT_BACKEND` | `memory` | `memory` (single instance), `redis` (hook ready; wire Redis client for multi-replica), or `disabled` |
| `REDIS_URL` | *(blank)* | Reserved for multi-replica rate limiting |
| `TRUST_PROXY_HEADERS` | `false` | Set `true` only behind a trusted reverse proxy (Nginx/Cloudflare/ALB) |

### Public Frontend Variables (Safe to Expose)
| Variable | Example |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://api.yourdomain.org` |
| `NEXT_PUBLIC_SITE_NAME` | `GrantScope India` |
| `NEXT_PUBLIC_SITE_URL` | `https://yourdomain.org` |

Never place `SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY`, or `SUPABASE_SERVICE_ROLE_KEY` in frontend env vars.

---

## 2. Database Setup (PostgreSQL / Supabase)

1. Provision a PostgreSQL 15+ database (or Supabase project).
2. Set `DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME"`.
3. Verify offline DDL compatibility (already verified for migrations `0001`, `0002`, `0003`):
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m alembic upgrade head --sql
   ```
4. Apply migrations against the live PostgreSQL server:
   ```powershell
   alembic upgrade head
   ```
5. Seed the 10 primary categories & 10 development sectors (idempotent, **zero fake opportunities**):
   ```powershell
   python -m app.seed
   ```
6. Create the first `super_admin` securely (prompts for password via `getpass`):
   ```powershell
   python -m app.create_admin --email admin@yourdomain.org --full-name "Admin Name" --role super_admin
   ```

---

## 3. Migrations & Rollbacks

- Check current revision: `alembic current`
- Upgrade to latest: `alembic upgrade head`
- Roll back one migration (always back up first!): `alembic downgrade -1`
- Roll back cleanly to base (destroys schema — staging only): `alembic downgrade base`

---

## 4. Safe Backup & Restore

### PostgreSQL
```bash
# Backup (custom compressed format)
pg_dump "$DATABASE_URL" --format=custom --file=backup_$(date +%Y%m%d_%H%M%S).dump

# Restore into a target database
pg_restore --clean --if-exists --dbname="$TARGET_DATABASE_URL" backup_YYYYMMDD_HHMMSS.dump
```

### Local SQLite (`backend/local_dev.db`)
Never overwrite `local_dev.db` directly. Create a consistent snapshot using Python:
```powershell
python -c "import sqlite3; src=sqlite3.connect('backend/local_dev.db'); dst=sqlite3.connect('backend/local_dev.backup.db'); src.backup(dst); dst.close(); src.close()"
```

---

## 5. Docker Deployment (Optional)

Once Docker is installed on your target host:
```bash
export POSTGRES_PASSWORD="strong-random-password"
export SECRET_KEY="$(openssl rand -hex 32)"
export CORS_ORIGINS="https://yourdomain.org"
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seed
```

---

## 6. Pre-Launch Checklist
- [ ] Replace `ENVIRONMENT=development` with `ENVIRONMENT=production` (enables `Secure` HttpOnly cookies).
- [ ] Configure strong `SECRET_KEY` and verify `/api/v1/admin/settings` shows `secret_key_configured: true`.
- [ ] Configure exact `CORS_ORIGINS` (HTTPS only).
- [ ] Run `alembic upgrade head` and `python -m app.seed` against live PostgreSQL.
- [ ] Provision first `super_admin` via `python -m app.create_admin`.
- [ ] Add `GEMINI_API_KEY` and test one controlled source ingestion in `/admin/automation`.
- [ ] Wire transactional email provider behind `NotificationProvider` before promising email alerts.
- [ ] Replace legal template copy on `/privacy` and `/terms` with counsel-reviewed text.
- [ ] Configure reverse-proxy TLS, rate limiting (or Redis), log aggregation, and scheduled `pg_dump` backups.
- [ ] Confirm `GET /health` returns `database_connected: true` and `status: "ok"`.
