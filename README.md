# PathPilot AI

> **Your Skills. Your Potential. Your Career.**  
> AI-powered Student Career Development Platform

---

## Tech Stack
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Shadcn UI, React Router, TanStack Query, React Hook Form, Zod, Lucide Icons, Recharts, Playwright (E2E)
- **Backend:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 16, Redis 7, Celery (Worker + Beat), Uvicorn, PyMuPDF, spaCy, Scikit-learn, Pytest
- **Infrastructure & CI:** Docker, Docker Compose, Nginx, Vercel, GitHub Actions, `pg_dump` / `pg_restore` backup scripts

---

## Quick Start (Docker Compose)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Update placeholder passwords/secrets inside `.env` (in `APP_ENV=production`, `SECRET_KEY` and `JWT_SECRET_KEY` must be >= 32-character non-placeholder secrets). Never commit `.env`.
3. Start PostgreSQL, Redis, FastAPI backend, Celery worker/beat, and Vite frontend:
   ```bash
   docker compose up --build -d
   ```
4. Run Alembic database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
5. Optional CLI operations:
   ```bash
   # Bootstrap a super_admin / admin operator
   docker compose exec backend python -m app.cli create-admin --email admin@pathpilot.local --password "<strong-password>" --role super_admin

   # Trigger an immediate external job provider sync
   docker compose exec backend python -m app.cli sync-jobs
   ```
6. Verify endpoints:
   - Frontend App: `http://localhost:5173`
   - Backend Liveness: `http://localhost:8000/api/v1/health`
   - Backend Readiness: `http://localhost:8000/api/v1/health/ready`
   - API Docs (dev): `http://localhost:8000/docs`

---

## Local Development (Without Full-Stack Containers)

### 1. Environment
Copy `.env.example` to `.env` and ensure PostgreSQL and Redis are running (e.g., `docker compose up -d postgres redis`).

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install --upgrade pip
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run backend quality checks & tests:
```bash
ruff check .
mypy app
pytest
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Run frontend quality checks, production build, and Playwright E2E suite (with Docker Compose running):
```bash
npm run lint
npm run typecheck
npm run build
npm run test:e2e
```

---

## Production Deployment & Backup Verification
- **Frontend Static Build:** Use [frontend/Dockerfile.prod](file:///e:/GitHub%20Projects/PathpailotAi/frontend/Dockerfile.prod) (multi-stage Nginx with [frontend/nginx.conf](file:///e:/GitHub%20Projects/PathpailotAi/frontend/nginx.conf)) or [frontend/vercel.json](file:///e:/GitHub%20Projects/PathpailotAi/frontend/vercel.json) on Vercel.
- **Database Backups:** Run [infra/backup/pg_backup.sh](file:///e:/GitHub%20Projects/PathpailotAi/infra/backup/pg_backup.sh) and verify backup integrity with [infra/backup/pg_restore_verify.sh](file:///e:/GitHub%20Projects/PathpailotAi/infra/backup/pg_restore_verify.sh).
- **CI Workflow:** Automated backend, frontend, and Playwright verification is configured in [.github/workflows/ci.yml](file:///e:/GitHub%20Projects/PathpailotAi/.github/workflows/ci.yml).
- **Full Runbook:** See [docs/deployment.md](file:///e:/GitHub%20Projects/PathpailotAi/docs/deployment.md).

---

## Documentation
- [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md)
- [Architecture](./docs/architecture.md)
- [Database Schema](./docs/database-schema.md)
- [API Contracts](./docs/api-contracts.md)
- [Security](./docs/security.md)
- [Decisions](./docs/decisions.md)
- [Deployment](./docs/deployment.md)
- [Progress](./docs/progress.md)
