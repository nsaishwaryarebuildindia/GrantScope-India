# PROJECT_PLAN.md — AI-Powered CSR & Grant Opportunity Intelligence Platform

> **Brand Placeholder:** `GrantScope India` (configurable via `SITE_NAME` / `NEXT_PUBLIC_SITE_NAME`).
> **Primary Focus:** India — CSR funding, NGO & foundation grants, government grants & schemes, tenders, RFPs, and calls for proposals.
> **Core Principle:** Zero fabricated data. All statistics and opportunities come strictly from PostgreSQL. Unknown fields remain `null` in the database and display as `"Not specified"`.

---

## 1. Technical Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js / React)                      │
│  App Router · TypeScript · Tailwind CSS · SSR/ISR · Dynamic SEO        │
│  • Public Discovery Site (/, /opportunities, /categories/[slug], ...)  │
│  • Secure Admin Dashboard (/admin/*) — Stage 3                         │
│  • Automation Monitoring Console (/admin/automation) — Stage 3/6       │
└───────────────────────────────┬────────────────────────────────────────┘
                                │ REST API (JSON over HTTPS)
                                │ (No direct DB or AI keys in frontend)
┌───────────────────────────────▼────────────────────────────────────────┐
│                       BACKEND API (Python / FastAPI)                   │
│  • Public Opportunity, Category, Sector, Org & Stats Endpoints         │
│  • Newsletter Subscription Endpoint                                    │
│  • Auth & RBAC Admin Endpoints (JWT / Supabase Auth compatible)        │
│  • Verification, Approval & Publishing Workflow Service                │
│  • Source Registry & Automation Control Endpoints                      │
│  • Structured Logging, Rate Limiting, Input Validation (Pydantic v2)   │
└───────────────┬───────────────────────────────────┬────────────────────┘
                │ SQLAlchemy 2.0 + Alembic          │ Job Queue / Trigger
┌───────────────▼───────────────┐   ┌───────────────▼────────────────────┐
│    DATABASE (PostgreSQL)      │   │  AUTOMATION WORKERS (Python)       │
│  (Supabase-compatible)        │   │  Independent from Frontend/API     │
│  11 normalized tables with    │◄──┤  • RSS/Atom & HTML/PDF extractors  │
│  FKs, indexes, timestamps &   │   │  • Playwright (permitted pages)    │
│  unique constraints           │   │  • Gemini AI Provider Interface    │
└───────────────────────────────┘   │  • Dedup, Deadline & Publish jobs  │
                                    └────────────────────────────────────┘
```

### Architectural Principles
1. **Strict Separation of Concerns:** Frontend never connects directly to the Gemini API, database service-role keys, or automation workers.
2. **Database-First Truth:** Public homepage stats, featured/latest/closing-soon lists, and category pages render strictly from database queries. Empty databases render clean, informative empty states.
3. **Configurable AI Provider:** An abstract `AIProvider` interface allows swapping Google Gemini for another LLM without changing pipeline orchestration code.
4. **Honest Integration Status:** No external integration (Gemini, Playwright, RSS, SMTP, authorized LinkedIn API) reports as active without valid credentials and verified connectivity checks.
5. **Human-in-the-Loop Default:** Default workflow requires admin approval (`NEEDS_VERIFICATION -> APPROVED -> PUBLISHED`). Auto-publishing from trusted sources is modeled as an explicit future option, disabled by default.

---

## 2. Database Architecture (PostgreSQL)

All tables use UUID primary keys, `created_at` and `updated_at` UTC timestamps, foreign keys, appropriate indexes, and unique constraints.

### Required Tables (11)

1. **`categories`**
   - `id` (UUID, PK), `name` (VARCHAR, unique), `slug` (VARCHAR, unique, indexed), `description` (TEXT), `icon` (VARCHAR), `display_order` (INT), `is_active` (BOOL), `created_at`, `updated_at`.
   - Seeded with the 10 primary categories:
     1. CSR Funding (`csr-funding`)
     2. Government Grants & Schemes (`government-grants-schemes`)
     3. NGO & Foundation Grants (`ngo-foundation-grants`)
     4. Skill Development & Education (`skill-development-education`)
     5. Environment & Sustainability (`environment-sustainability`)
     6. Rural Development & Livelihood (`rural-development-livelihood`)
     7. Women Empowerment (`women-empowerment`)
     8. Coffee Board (`coffee-board`)
     9. Spices Board (`spices-board`)
     10. Plantation Boards (`plantation-boards`)

2. **`sectors`**
   - `id` (UUID, PK), `name` (VARCHAR, unique), `slug` (VARCHAR, unique, indexed), `description` (TEXT), `is_active` (BOOL), `created_at`, `updated_at`.

3. **`organisations`**
   - `id` (UUID, PK), `name` (VARCHAR, indexed), `slug` (VARCHAR, unique, indexed), `organisation_type` (VARCHAR), `website_url` (TEXT, nullable), `description` (TEXT, nullable), `headquarters_state` (VARCHAR, nullable), `is_verified` (BOOL), `created_at`, `updated_at`.

4. **`opportunities`**
   - `id` (UUID, PK), `slug` (VARCHAR, unique, indexed) — SEO URL e.g. `/opportunities/rural-education-csr-funding`
   - `title` (VARCHAR, not null, indexed)
   - `organisation_id` (UUID, FK -> `organisations.id`, nullable)
   - `organisation_name_raw` (VARCHAR, nullable)
   - `organisation_website` (TEXT, nullable)
   - `opportunity_type` (VARCHAR: `csr_funding`, `government_grant`, `foundation_grant`, `tender`, `rfp`, `call_for_proposals`, `fellowship`, `subsidy`, `other`)
   - `category_id` (UUID, FK -> `categories.id`, nullable, indexed)
   - `sector_id` (UUID, FK -> `sectors.id`, nullable, indexed)
   - `short_description` (TEXT, nullable)
   - `description` (TEXT, nullable)
   - `funding_amount_text` (VARCHAR, nullable)
   - `funding_amount_min` (NUMERIC(15,2), nullable)
   - `funding_amount_max` (NUMERIC(15,2), nullable)
   - `currency` (VARCHAR(10), nullable, default `INR`)
   - `eligible_applicants` (TEXT, nullable)
   - `geographic_eligibility` (TEXT, nullable)
   - `state_eligibility` (JSONB, nullable)
   - `district_eligibility` (JSONB, nullable)
   - `registration_requirements` (TEXT, nullable)
   - `required_documents` (JSONB, nullable)
   - `opening_date` (DATE, nullable)
   - `application_deadline` (DATE, nullable, indexed)
   - `announcement_date` (DATE, nullable)
   - `last_verified_at` (TIMESTAMPTZ, nullable)
   - `official_application_url` (TEXT, nullable)
   - `original_source_url` (TEXT, not null, indexed)
   - `canonical_url` (TEXT, nullable, unique where not null)
   - `source_id` (UUID, FK -> `source_registry.id`, nullable)
   - `status` (VARCHAR, indexed): `discovered`, `extracted`, `needs_verification`, `approved`, `published`, `rejected`, `duplicate`, `expired`, `failed_extraction`
   - `admin_approval_status` (VARCHAR: `pending`, `approved`, `rejected`, `changes_requested`)
   - `ai_extraction_confidence` (NUMERIC(4,3), nullable)
   - `is_featured` (BOOL, default false, indexed)
   - `published_at` (TIMESTAMPTZ, nullable, indexed)
   - `content_hash` (VARCHAR(64), nullable, indexed)
   - `duplicate_of_id` (UUID, FK -> `opportunities.id`, nullable)
   - `raw_extracted_payload` (JSONB, nullable)
   - `created_at`, `updated_at`

5. **`source_registry`**
   - `id` (UUID, PK), `source_name` (VARCHAR), `source_url` (TEXT, unique), `organisation_id` (UUID, FK -> `organisations.id`, nullable), `source_type` (VARCHAR), `monitoring_method` (VARCHAR: `rss`, `http_html`, `playwright`, `pdf`, `api`), `monitoring_frequency_minutes` (INT, default 1440), `is_active` (BOOL), `is_trusted_source` (BOOL, default false), `auto_publish_eligible` (BOOL, default false), `respects_robots_txt` (BOOL, default true), `last_checked_at` (TIMESTAMPTZ, nullable), `last_successful_check_at` (TIMESTAMPTZ, nullable), `consecutive_failures` (INT, default 0), `monitoring_config` (JSONB), `created_at`, `updated_at`.

6. **`source_checks`**
   - `id` (UUID, PK), `source_id` (UUID, FK -> `source_registry.id`, indexed), `started_at`, `completed_at`, `status` (`success`, `failed`, `skipped`, `blocked_by_robots`), `http_status` (INT, nullable), `items_discovered` (INT), `items_new` (INT), `error_message` (TEXT, nullable), `metadata` (JSONB), `created_at`, `updated_at`.

7. **`extraction_jobs`**
   - `id` (UUID, PK), `source_check_id` (UUID, FK -> `source_checks.id`, nullable), `opportunity_id` (UUID, FK -> `opportunities.id`, nullable), `target_url` (TEXT), `job_type` (`html`, `pdf`, `playwright`, `rss_item`, `ai_analysis`), `status` (`queued`, `processing`, `completed`, `failed`, `duplicate`), `attempts` (INT), `max_attempts` (INT), `ai_provider` (VARCHAR, nullable), `ai_model` (VARCHAR, nullable), `ai_confidence` (NUMERIC(4,3), nullable), `error_message` (TEXT, nullable), `extracted_data` (JSONB, nullable), `started_at`, `completed_at`, `created_at`, `updated_at`.

8. **`verification_records`**
   - `id` (UUID, PK), `opportunity_id` (UUID, FK -> `opportunities.id`, indexed), `verifier_type` (`automated`, `admin`), `verified_by_admin_id` (UUID, FK -> `admin_users.id`, nullable), `decision` (`pending`, `approved`, `rejected`, `needs_changes`, `flagged_duplicate`), `source_authentic` (BOOL, nullable), `deadline_verified` (BOOL, nullable), `url_reachable` (BOOL, nullable), `notes` (TEXT, nullable), `field_diff` (JSONB, nullable), `created_at`, `updated_at`.

9. **`admin_users`**
   - `id` (UUID, PK), `email` (VARCHAR, unique, indexed), `full_name` (VARCHAR), `hashed_password` (TEXT), `role` (`super_admin`, `editor`, `reviewer`, `viewer`), `is_active` (BOOL), `last_login_at` (TIMESTAMPTZ, nullable), `created_at`, `updated_at`.

10. **`automation_logs`**
    - `id` (UUID, PK), `module_name` (VARCHAR, indexed), `level` (`DEBUG`, `INFO`, `WARNING`, `ERROR`), `event_type` (VARCHAR), `message` (TEXT), `source_id` (UUID, FK -> `source_registry.id`, nullable), `opportunity_id` (UUID, FK -> `opportunities.id`, nullable), `job_id` (UUID, FK -> `extraction_jobs.id`, nullable), `details` (JSONB, nullable), `created_at`, `updated_at`.

11. **`newsletter_subscribers`**
    - `id` (UUID, PK), `email` (VARCHAR, unique, indexed), `organisation_name` (VARCHAR, nullable), `preferred_categories` (JSONB, nullable), `is_confirmed` (BOOL, default false), `is_active` (BOOL, default true), `subscribed_at` (TIMESTAMPTZ), `unsubscribed_at` (TIMESTAMPTZ, nullable), `created_at`, `updated_at`.

### Indexes & Constraints
- Composite index on `opportunities(status, published_at DESC)`.
- B-tree indexes on `application_deadline`, `category_id`, `sector_id`, `organisation_id`, `is_featured`, `content_hash`.
- Unique constraints on `categories.slug`, `sectors.slug`, `organisations.slug`, `opportunities.slug`, `source_registry.source_url`, `admin_users.email`, `newsletter_subscribers.email`.
- Partial unique index on `opportunities.canonical_url WHERE canonical_url IS NOT NULL`.

---

## 3. Component Architecture (Frontend)

- **Layout:** `SiteHeader`, `MobileNav`, `SiteFooter`
- **Homepage Sections (A–L):** `HeroSearch`, `StatsStrip` (real DB counts), Featured / Latest / Closing Soon strips, `CategoryGrid` (10 categories), `SectorGrid`, `OrganisationGrid`, `HowItWorks`, `NewsletterForm`
- **Discovery & Detail:** `OpportunityCard`, `OpportunityFilters`, `OpportunitySortBar`, `Pagination`, `StatusBadge`, `EmptyState`, SEO detail view (`/opportunities/[slug]`)
- **UI Primitives:** Reusable Button, Badge, Card, Input, Select, Skeleton components
- **Admin (Stage 3):** Separate protected `/admin/*` layout with overview, approvals queue, source registry, automation monitoring, organisations, categories, and settings
- **Design Direction:** Clean white background, navy blue & medium blue primary palette, light grey secondary sections, subtle borders/shadows, modern typography, high readability, responsive mobile & desktop layouts

---

## 4. Backend Modules

- `app/core/` — Environment configuration (`pydantic-settings`), database engine/session, security (password hashing, JWT helpers), exception handlers
- `app/models/` — SQLAlchemy 2.0 ORM models for all 11 required tables
- `app/schemas/` — Pydantic v2 request/response DTOs
- `app/api/v1/` — Versioned REST routers (health, stats, opportunities, categories, sectors, organisations, newsletter, admin stub)
- `app/services/` — Opportunity filtering/sorting/pagination/stats, newsletter service, workflow transitions
- `app/automation/` — Independently testable modules A–J:
  - A. `discovery.py` — Find relevant funding announcements
  - B. `monitoring.py` — Robots-aware periodic checks on registered sources
  - C. `extraction.py` — HTML (BeautifulSoup), RSS/Atom, PDF, Playwright extractors
  - D. `ai_provider.py` + `ai_analysis.py` — Configurable AI provider (Gemini) & funding detection
  - E. `classification.py` — Category, sector & opportunity type assignment
  - F. `eligibility.py` — NGO registration & eligibility extraction
  - G. `verification.py` — Source authenticity & detail verification
  - H. `deduplication.py` — Canonical URL, hash & title similarity deduplication
  - I. `deadline.py` — Upcoming & expired deadline tracking
  - J. `publishing.py` — Approved opportunity publishing via backend API
- `alembic/` — Schema migrations
- `tests/` — Pytest automated tests

---

## 5. Automation Workflow

```
DISCOVERED → EXTRACTED → NEEDS_VERIFICATION → APPROVED → PUBLISHED
```

Alternate states: `rejected`, `duplicate`, `expired`, `failed_extraction`.

- Default publishing mode requires **human admin approval**.
- Trusted-source auto-publishing is supported in the schema (`is_trusted_source`, `auto_publish_eligible`) but disabled by default.
- Monitoring strictly respects `robots.txt`, site terms, and rate limits. No authentication bypassing, CAPTCHA solving, or unauthorized LinkedIn scraping.

---

## 6. REST API Endpoints (`/api/v1`)

### Public Endpoints (Stage 1–2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Service and database health check |
| `GET` | `/api/v1/stats` | Live DB stats (total published, open, orgs, recent 30d) |
| `GET` | `/api/v1/categories` | Active categories with published counts |
| `GET` | `/api/v1/categories/{slug}` | Category metadata and counts |
| `GET` | `/api/v1/sectors` | Active development sectors with counts |
| `GET` | `/api/v1/organisations` | Funding organisations with published counts |
| `GET` | `/api/v1/opportunities` | Search, filter, sort & paginate published opportunities |
| `GET` | `/api/v1/opportunities/featured` | Featured published opportunities |
| `GET` | `/api/v1/opportunities/closing-soon` | Open opportunities closing soon |
| `GET` | `/api/v1/opportunities/{slug}` | Individual opportunity detail by SEO slug |
| `POST` | `/api/v1/newsletter/subscribe` | Validate and store newsletter subscriber |

### Planned Admin & Automation Endpoints (Stage 3–6)
- `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `GET /api/v1/auth/me`
- `GET/POST/PATCH/DELETE /api/v1/admin/opportunities`
- `POST /api/v1/admin/opportunities/{id}/approve|reject|publish`
- `GET/POST/PATCH/DELETE /api/v1/admin/sources`
- `POST /api/v1/admin/sources/{id}/check`
- `GET /api/v1/admin/automation/overview|logs|jobs`
- `GET/POST/PATCH /api/v1/admin/categories|sectors|organisations`
- `GET/PATCH /api/v1/admin/settings`

---

## 7. Folder Structure

```
CSR-Grant-Intelligence-Platform/
├── PROJECT_PLAN.md
├── README.md
├── .env.example
├── .gitignore
├── backend/
│   ├── alembic/versions/
│   ├── app/
│   │   ├── api/v1/
│   │   ├── automation/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   └── tests/
└── frontend/
    ├── public/
    └── src/
        ├── app/
        │   ├── about/
        │   ├── admin/
        │   ├── categories/[slug]/
        │   ├── contact/
        │   └── opportunities/[slug]/
        ├── components/
        │   ├── home/
        │   ├── layout/
        │   ├── opportunities/
        │   └── ui/
        └── lib/
```

---

## 8. Security, SEO & Performance
- **Security:** Environment variables only, password hashing, JWT/RBAC, Pydantic input validation, parameterized SQLAlchemy queries, CORS allowlist, security headers, rate limiting, audit logs, XSS-safe React rendering.
- **SEO:** SEO-friendly slugs, dynamic metadata, Open Graph tags, XML sitemap, `robots.txt`, structured data.
- **Performance:** Server-side rendering, database pagination, composite indexes, lightweight client components, accessible navigation.

---

## 9. 7-Stage Development Roadmap

- [x] **Foundation Docs & Structure:** `PROJECT_PLAN.md`, `README.md`, `.env.example`, `.gitignore`, initial folder scaffold
- [x] **Stage 1:** Backend foundation (FastAPI, SQLAlchemy models for 11 tables, Alembic migrations, category/sector seed, automation module interfaces A–J, pytest suite)
- [x] **Stage 2:** Public website (Next.js/Tailwind design system, homepage sections A–L, 10 category pages, search/filters/sorting/pagination, opportunity detail pages, SEO)
- [x] **Stage 3:** Authentication, admin dashboard, opportunity CRUD, approval & publishing workflow
- [ ] **Stage 4:** Source registry, RSS/Atom monitoring, HTML/PDF extraction, permitted Playwright monitoring
- [ ] **Stage 5:** Gemini AI integration, structured JSON extraction, classification, eligibility, verification & deduplication
- [ ] **Stage 6:** Full automation pipeline orchestration, scheduling, retries, automation monitoring dashboard
- [ ] **Stage 7:** End-to-end testing, bug fixes, performance tuning, production deployment configs & docs
