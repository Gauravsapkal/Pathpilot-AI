# PathPilot AI

> **Your Skills. Your Potential. Your Career.**  
> AI-powered Student Career Development Platform

---

## Tech Stack
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Shadcn UI, React Router, TanStack Query, React Hook Form, Zod, Lucide Icons, Recharts
- **Backend:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 16, Redis 7, Uvicorn, Pytest
- **Infrastructure:** Docker, Docker Compose

---

## Quick Start (Docker Compose)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Update placeholder passwords/secrets inside `.env` (never commit `.env`).
3. Start PostgreSQL, Redis, FastAPI backend, and Vite frontend:
   ```bash
   docker compose up --build -d
   ```
4. Run Alembic database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
5. Verify endpoints:
   - Frontend Health UI: `http://localhost:5173`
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

Run frontend quality checks & build:
```bash
npm run lint
npm run typecheck
npm run build
```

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
