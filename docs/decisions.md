# Architecture Decision Records (ADR)

This document records major technical and product decisions for **PathPilot AI**, their rationale, alternatives considered, and trade-offs.

---

## ADR-001: Monorepo Layout with Separate `frontend/` and `backend/` Services
- **Status:** Accepted
- **Context:** PathPilot AI pairs a React/TypeScript SPA with a Python/FastAPI backend, Celery workers, and ML/NLP tooling.
- **Decision:** Use a single Git monorepo with top-level `frontend/`, `backend/`, `docs/`, and `infra/` (or root `docker-compose.yml`).
- **Rationale:** Enables atomic cross-layer PRs, shared documentation, unified Docker Compose local orchestration, and independent deployment targets (Vercel for `frontend/`, Render/Railway for `backend/`).
- **Trade-off:** CI workflows must scope lint/test jobs per directory to keep build times fast.

## ADR-002: India-First Student Taxonomy with Global Remote Support
- **Status:** Accepted (Confirmed in Phase 0 Discovery)
- **Context:** Target users span school students through graduates/freshers. Education systems and job markets vary significantly by region.
- **Decision:** Model education levels around India-first tiers (`class_10`, `class_12`, `diploma`, `undergraduate`, `postgraduate`, `graduate_fresher`) while supporting global remote job listings and `INR`/`USD` salary display.
- **Rationale:** Matches primary student demographics without locking out international remote opportunities from Himalayas, Greenhouse, or Lever.

## ADR-003: HttpOnly Cookie Refresh Tokens + In-Memory JWT Access Tokens
- **Status:** Accepted (Confirmed in Phase 0 Discovery)
- **Context:** Frontend (Vercel) and Backend (Render/Railway) may be hosted on separate origins or subdomains (`app.domain` and `api.domain`). LocalStorage JWT storage exposes tokens to XSS.
- **Decision:**
  - Store short-lived JWT access tokens (15 min) **only in React memory** (never `localStorage`/`sessionStorage`).
  - Deliver rotating refresh tokens (7–14 days) in `HttpOnly`, `Secure`, `SameSite` cookies scoped to `/api/v1/auth`.
  - Use a shared parent domain (`app.pathpilot.ai` + `api.pathpilot.ai` with `SameSite=Lax`) in production or explicit `SameSite=None; Secure` + CSRF double-submit/Origin verification when cross-site.
- **Rationale:** Protects refresh tokens from XSS while keeping API authorization stateless via `Authorization: Bearer <access_token>`.

## ADR-004: Strict Email Verification Gate & Minor Privacy Guardrails
- **Status:** Accepted (Confirmed in Phase 0 Discovery)
- **Context:** Platform users include school students (minors 13+). Unverified accounts risk spam and invalid password-reset recovery.
- **Decision:**
  - Require age 13+ confirmation at registration.
  - Require email verification before accessing core student workflows (local dev uses Mailpit + structured console logging; production uses SMTP/Resend).
  - Keep all student profiles private by default (no public profile directory).
  - Require explicit per-user opt-in consent (`ai_data_consent`) before sending profile or resume text to external LLM APIs.
- **Rationale:** Minimizes minor privacy exposure, avoids unauthorized third-party data sharing, and satisfies email ownership verification.

## ADR-005: Deterministic Weighted Recommendation Engine + Separate Experimental ML Pipeline
- **Status:** Accepted
- **Context:** Early-stage platforms lack validated student career outcome labels. Claiming a heuristic is a "trained ML model" violates product honesty rules.
- **Decision:**
  - Production recommendations in Phase 5 use an explicit, deterministic weighted scoring algorithm (`50%` skills, `30%` interests, `20%` education compatibility) implemented in Python/Pandas/NumPy with versioned career datasets and explainable breakdown strings.
  - Maintain a separate offline experimental Scikit-learn training/evaluation pipeline under `backend/app/ml/experimental/` that is never promoted to production without documented cross-validation metrics and approval.
- **Rationale:** Guarantees reproducibility, transparency, and zero-cold-start reliability while honoring AI honesty standards.

## ADR-006: Independent Job Provider Adapters + Celery/Redis Sync (No Request-Time Scraping)
- **Status:** Accepted
- **Context:** External job APIs enforce strict rate limits, pagination, and licensing rules. Fetching providers on every user search would cause latency spikes and quota exhaustion.
- **Decision:**
  - Implement isolated adapters (`base.py`, `himalayas.py`, `greenhouse.py`, `lever.py`, `adzuna.py`) behind a DB-configurable provider registry (`job_sources`).
  - Synchronize via Celery beat/worker schedules into PostgreSQL (`jobs`), deduplicating and preserving original apply URLs and attribution.
  - Leave Adzuna disabled by default until valid licensed credentials are configured; manage permitted Greenhouse/Lever company board tokens in admin configuration.
- **Rationale:** Ensures sub-100ms search latency, resilient failure isolation, and strict compliance with API terms.

## ADR-007: Server-Side LLM Abstraction with Rules-Based Demo Fallback
- **Status:** Accepted (Confirmed in Phase 0 Discovery)
- **Context:** API keys must never touch the frontend, external LLM outages or unconfigured keys must not crash the app, and students must be able to opt out of third-party AI.
- **Decision:** Implement an abstract `LLMProvider` interface in `backend/app/integrations/llm/` supporting Gemini API (default) and OpenAI-compatible endpoints, plus a deterministic rules-based career assistant fallback (`mode="rules_demo"`) clearly labeled in UI responses whenever no key is configured or user consent is disabled.
- **Rationale:** Prevents vendor lock-in, guarantees offline/local testability, and enforces transparent AI labeling.

## ADR-008: Ephemeral Resume Processing by Default + Private Object Storage Opt-In
- **Status:** Accepted (Confirmed in Phase 0 Discovery)
- **Context:** Student resumes contain PII (phone numbers, addresses, academic records). Retaining raw PDFs indefinitely increases breach impact.
- **Decision:** Validate MIME/magic bytes and file size in memory, extract text via PyMuPDF in ephemeral memory/temp buffers, immediately purge the raw PDF after analysis, and store files in private S3-compatible storage (MinIO in Docker, S3/R2 in prod) **only** when the student explicitly opts to save their resume or uploads portfolio evidence.
- **Rationale:** Enforces data minimization while supporting optional portfolio/resume persistence.
