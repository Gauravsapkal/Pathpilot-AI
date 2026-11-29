# PathPilot AI — Deployment Architecture

> **Version:** 1.0 (Phase 0 Blueprint)

---

## 1. Environments

| Environment | Frontend | Backend API & Workers | Database & Cache | Object Storage | Email |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Local Development** | Vite dev server / Docker container (`:5173`) | Uvicorn + Celery worker/beat (`:8000`) | Docker PostgreSQL 16 (`:5432`) + Redis 7 (`:6379`) | Docker MinIO (`:9000`) | Docker Mailpit (`:1025` SMTP / `:8025` UI) |
| **Staging / Preview** | Vercel Preview Deployments | Render / Railway Staging Service | Managed PostgreSQL + Managed Redis | Private S3 / Cloudflare R2 staging bucket | Resend / SMTP sandbox |
| **Production** | Vercel (Static SPA + CDN) | Render / Railway (API containers + Celery worker + Celery beat) | Managed PostgreSQL (automated daily backups + PITR) + Managed Redis (TLS) | Private AWS S3 or Cloudflare R2 bucket (no public ACLs) | Resend / Verified Transactional SMTP |

---

## 2. Production Topology Diagram

```mermaid
flowchart LR
    User["Student / Admin Browser"] -->|HTTPS| Vercel["Vercel CDN (React SPA)"]
    User -->|HTTPS + WSS| LB["API Gateway / TLS (api.pathpilot.ai)"]
    LB --> API["FastAPI Containers (Uvicorn/Gunicorn)"]
    API --> PG[("Managed PostgreSQL 16")]
    API --> Redis[("Managed Redis (TLS)")]
    API --> S3[("Private S3 / R2 Bucket")]
    Beat["Celery Beat"] --> Redis
    Worker["Celery Workers"] --> Redis
    Worker --> PG
    Worker --> Email["Transactional Email (Resend/SMTP)"]
    Worker --> ExtJobs["External Job APIs"]
    API --> ExtLLM["External LLM APIs"]
```

---

## 3. Container & Migration Strategy

- **Multi-stage Dockerfiles & Hosting Targets:**
  - [backend/Dockerfile](file:///e:/GitHub%20Projects/PathpailotAi/backend/Dockerfile): Python 3.12-slim base, non-root `appuser`, pinned dependencies, runs `uvicorn` (or `celery` entrypoint override for worker/beat).
  - [frontend/Dockerfile](file:///e:/GitHub%20Projects/PathpailotAi/frontend/Dockerfile): Node 22-alpine local development container (`npm run dev`).
  - [frontend/Dockerfile.prod](file:///e:/GitHub%20Projects/PathpailotAi/frontend/Dockerfile.prod): Multi-stage Node 22 build stage (`npm ci && npm run build`) -> `nginx:1.27-alpine` serving static Vite chunks with SPA fallback, static asset caching, and security headers via [frontend/nginx.conf](file:///e:/GitHub%20Projects/PathpailotAi/frontend/nginx.conf).
  - [frontend/vercel.json](file:///e:/GitHub%20Projects/PathpailotAi/frontend/vercel.json): Vercel SPA rewrite rules, security headers, and immutable asset cache configuration.
- **Database Migrations:**
  - Alembic migrations run as a pre-deploy release command (`alembic upgrade head`) before new API containers receive traffic.
  - Migrations must be backward-compatible across rolling deploys (expand-then-contract pattern).
- **Backup & Recovery Runbook:**
  - Managed PostgreSQL daily snapshots + Point-in-Time Recovery (PITR) where supported, supplemented by [infra/backup/pg_backup.sh](file:///e:/GitHub%20Projects/PathpailotAi/infra/backup/pg_backup.sh) (compressed custom-format `pg_dump` with retention pruning) and [infra/backup/pg_restore_verify.sh](file:///e:/GitHub%20Projects/PathpailotAi/infra/backup/pg_restore_verify.sh) (verifies dump archive readability via `pg_restore --list` and optional isolated restore dry-run).
- **Runtime Hardening, CI & Observability:**
  - [validate_production_safety](file:///e:/GitHub%20Projects/PathpailotAi/backend/app/core/config.py) fails startup fast when `APP_ENV=production` is configured with default or `< 32`-char `SECRET_KEY` / `JWT_SECRET_KEY`.
  - Middleware emits `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/v1/auth/*`, and `Strict-Transport-Security` in `production`, alongside a sanitized unhandled `500` JSON envelope.
  - `GET /api/v1/health` (liveness) and `GET /api/v1/health/ready` (verifies PostgreSQL + Redis connectivity).
  - Structured JSON logs (`SafeJsonFormatter`) with correlation IDs and strict PII/secret redaction.
  - GitHub Actions CI ([.github/workflows/ci.yml](file:///e:/GitHub%20Projects/PathpailotAi/.github/workflows/ci.yml)) runs Ruff, Mypy, Pytest (against PostgreSQL 16 & Redis 7), ESLint, TypeScript check, Vite production bundle, and Playwright E2E tests.
