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

- **Multi-stage Dockerfiles:**
  - `backend/Dockerfile`: Python 3.12-slim base, non-root runtime user, pinned dependencies, runs `uvicorn` (or `celery` entrypoint override).
  - `frontend/Dockerfile`: Node 22 build stage -> static assets served via Vite preview or Nginx in local full-stack compose.
- **Database Migrations:**
  - Alembic migrations run as a pre-deploy release command (`alembic upgrade head`) before new API containers receive traffic.
  - Migrations must be backward-compatible across rolling deploys (expand-then-contract pattern).
- **Backup & Recovery:**
  - Managed PostgreSQL daily snapshots + Point-in-Time Recovery (PITR) where supported, plus documented `pg_dump` / `pg_restore` verification runbooks (finalized in Phase 11).
- **Health Checks & Observability:**
  - `GET /api/v1/health` (liveness) and `GET /api/v1/health/ready` (verifies PostgreSQL + Redis connectivity).
  - Structured JSON logs with correlation IDs and strict PII/secret redaction.
