# PathPilot AI — System Architecture

> **Version:** 1.0 (Phase 0 Blueprint)  
> **Tagline:** Your Skills. Your Potential. Your Career.

---

## 1. High-Level System Architecture

PathPilot AI uses a decoupled client-server architecture backed by PostgreSQL for relational state, Redis for caching, rate limiting, and Celery task brokering, and private S3-compatible object storage for opt-in file persistence.

```mermaid
flowchart TB
    subgraph Client["Frontend SPA (React + TypeScript + Vite)"]
        UI["Shadcn UI + Tailwind + Recharts"]
        Router["React Router (Protected Role Routes)"]
        Query["TanStack Query + In-Memory Access Token"]
        WSClient["WebSocket Client (Job & Progress Events)"]
    end

    subgraph Edge["Edge / Reverse Proxy"]
        HTTPS["TLS Termination + CORS + Origin Check"]
    end

    subgraph Backend["Backend API (FastAPI + Python 3.12+)"]
        API["Versioned REST Routers (/api/v1/*) + /ws"]
        Auth["Auth & RBAC (Argon2id + JWT + HttpOnly Refresh)"]
        RateLimit["Redis Rate Limiter"]
        Services["Domain Services Layer"]
        ML["Recommendation & NLP Services (Pandas / NumPy / Scikit-learn / PyMuPDF / spaCy)"]
        LLMAdapter["Server-Side LLM Adapter (Gemini / OpenAI-Compatible / Rules Fallback)"]
        JobRegistry["Job Provider Registry & Normalizer"]
    end

    subgraph Workers["Async Workers (Celery)"]
        Beat["Celery Beat Scheduler"]
        Worker["Celery Workers (Job Sync, Expiry, Email, Cleanup)"]
    end

    subgraph Data["Persistence & Storage"]
        PG[("PostgreSQL 16 (SQLAlchemy 2 + Alembic)")]
        Redis[("Redis 7 (Broker, Cache, Rate Limits, Pub/Sub)")]
        S3[("Private S3 / MinIO (Opt-In Resumes & Portfolio Evidence)")]
        Mail["Email Transport (Mailpit Dev / SMTP or Resend Prod)"]
    end

    subgraph External["External APIs (Server-Side Only)"]
        JobsAPI["Job APIs: Himalayas, Greenhouse, Lever, Adzuna"]
        LLMAPI["LLM APIs: Google Gemini / OpenAI-Compatible"]
    end

    UI --> Router --> Query --> HTTPS
    WSClient --> HTTPS
    HTTPS --> API
    API --> Auth
    API --> RateLimit --> Redis
    API --> Services
    Services --> ML
    Services --> LLMAdapter
    Services --> PG
    Services --> S3
    Services --> Redis

    Beat --> Redis --> Worker
    Worker --> JobRegistry --> JobsAPI
    Worker --> PG
    Worker --> Mail
    Worker --> Redis

    LLMAdapter --> LLMAPI
```

---

## 2. Frontend & Backend Boundaries

| Concern | Frontend (`frontend/`) | Backend (`backend/`) |
| :--- | :--- | :--- |
| **Rendering & Routing** | React SPA, React Router, responsive mobile/tablet/desktop layouts, keyboard navigation, accessible empty/loading/error states. | Never serves HTML pages; exposes JSON REST endpoints under `/api/v1` and WebSocket channels under `/api/v1/ws`. |
| **State & Validation** | React Hook Form + Zod client-side UX validation; TanStack Query server-state caching; in-memory access token state. | Authoritative Pydantic v2 schema validation, business-rule enforcement, ownership checks, and database transactions. |
| **Secrets & External APIs** | Zero API keys, zero DB credentials, zero direct calls to job boards or LLM APIs. | Holds all provider credentials, performs server-side HTTP calls with strict timeouts and retries, sanitizes responses. |
| **Auth & Permissions** | Route guards (`RequireAuth`, `RequireVerified`, `RequireRole`) for UX navigation only. | Enforces Argon2id verification, JWT signature validation, refresh-token rotation, email-verification gate, and server-side RBAC. |

---

## 3. Target Repository Layout

```text
PathpailotAi/
├── PROJECT_CONTEXT.md
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   ├── architecture.md
│   ├── database-schema.md
│   ├── api-contracts.md
│   ├── security.md
│   ├── decisions.md
│   ├── deployment.md
│   └── progress.md
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # config, logging, security, rate_limit, deps
│   │   ├── db/            # base, session, seed
│   │   ├── models/        # SQLAlchemy 2 ORM models
│   │   ├── schemas/       # Pydantic v2 request/response contracts
│   │   ├── api/v1/        # Thin FastAPI routers + WebSocket endpoints
│   │   ├── services/      # Domain logic (auth, profile, assessment, roadmap, jobs, ai, admin)
│   │   ├── ml/            # Deterministic recommender + experimental ML pipeline
│   │   ├── integrations/
│   │   │   ├── jobs/      # base, himalayas, greenhouse, lever, adzuna, normalizer, deduplicator
│   │   │   ├── llm/       # provider abstraction, gemini, openai_compat, rules_fallback
│   │   │   └── storage/   # S3/MinIO client + ephemeral temp handler
│   │   └── workers/       # Celery app + periodic tasks
│   └── tests/
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── playwright.config.ts
    ├── src/
    │   ├── app/           # router, providers, auth context
    │   ├── components/
    │   │   ├── ui/        # Shadcn primitives
    │   │   └── shared/    # AppShell, Sidebar, Header, DataTable, Charts, EmptyState
    │   ├── features/      # auth, profile, assessment, careers, roadmap, jobs, ai, portfolio, admin
    │   ├── lib/           # api-client, query-client, validators
    │   └── types/
    └── tests/
```

---

## 4. Core User Workflows

### 4.1 Student Workflow
1. **Onboarding & Verification:** Student registers (confirms age 13+) -> receives verification email -> verifies email -> completes structured profile (education level, branch, skills & proficiencies, interests, projects, career preferences).
2. **Discovery & Assessment:** Completes multi-format Career Assessment (save/resume supported) -> deterministic scoring produces interest/aptitude profile -> Recommendation Engine ranks 12+ curated careers with explainable match percentages and skill gaps.
3. **Preparation:** Selects target career -> inspects Skill Gap Matrix (compare up to 3 careers) -> generates personalized study-hour-aware Learning Roadmap -> tracks milestone/task completion -> builds recommended portfolio projects and practices curated Technical/HR interview questions.
4. **Job Discovery & Assistance:** Searches cached, deduplicated real job listings filtered by remote/hybrid/onsite, internship/fresher/full-time, skills, and location -> inspects explainable job match score -> saves jobs, clicks original `Apply Now` URL, and tracks manual application status -> optionally uploads PDF resume for local PyMuPDF/NLP extraction and uses consent-gated AI Career Assistant.

### 4.2 Administrator & Super Administrator Workflow
1. **Platform Governance:** Signs in via pre-provisioned admin account (no public admin signup).
2. **Catalog & Assessment Curation:** Manages career definitions, canonical skill taxonomy, assessment questions/weights, learning resources, and curated project templates.
3. **Job Provider Operations:** Enables/disables job adapters (`himalayas`, `greenhouse`, `lever`, `adzuna`), configures permitted company board tokens, inspects `job_sync_logs`, and triggers manual syncs.
4. **Monitoring & Audit:** Reviews student metrics, assessment completion, popular career paths, AI usage/fallback counts, and immutable `audit_logs`. Super Admins additionally manage `admin` role assignments.

---

## 5. External Job Integration Strategy

| Provider | Integration Pattern | Auth / Licensing | Known Limitations & Compliance Rules |
| :--- | :--- | :--- | :--- |
| **Himalayas Remote Jobs** | Public REST JSON feed (`himalayas.app/jobs/api`) | No key required for public feed (subject to fair-use rate limits) | Remote-centric listings; limited to published feed pagination; must preserve original apply link and Himalayas attribution. |
| **Greenhouse Job Board API** | Public per-company board JSON endpoint (`boards-api.greenhouse.io/v1/boards/{token}/jobs`) | Public board API per participating company | Requires curated list of permitted company `board_token` entries configured by Admin; rate-limit per host; no scraping of private portals. |
| **Lever Postings API** | Public per-company postings JSON endpoint (`api.lever.co/v0/postings/{company}`) | Public postings API per company | Requires curated list of permitted company slugs; HTML descriptions must be sanitized before storage/display; preserve original `hostedUrl`. |
| **Adzuna API** | REST search API (`api.adzuna.com/v1/api/jobs/{country}/search/{page}`) | `ADZUNA_APP_ID` + `ADZUNA_APP_KEY` (commercial license required for ongoing commercial service) | Disabled by default until licensed keys are configured; strict daily/monthly call quotas; must respect caching/expiry and never use evaluation-only keys for commercial production. |

### Sync Pipeline Guarantees
- **No request-time scraping:** Student searches query PostgreSQL only.
- **Deduplication:** Canonical fingerprint based on `(source_provider, external_job_id)` plus secondary cross-source heuristic `(normalized_title, normalized_company, normalized_location)` to prevent duplicate display.
- **Resilience:** Exponential backoff on `429`/`5xx`, circuit breaker/health status in `job_sources`, per-run audit in `job_sync_logs`, automatic marking of expired listings (`is_active = false`).
- **Real-time UI:** Celery publishes sync/update events to Redis Pub/Sub -> FastAPI WebSocket pushes lightweight refresh notifications to connected clients.

---

## 6. AI, ML & NLP Architecture

### 6.1 Career Recommendation Engine (`backend/app/ml/`)
- **Production Engine (Deterministic Weighted Scoring):**
  - **Skills Compatibility (50%):** Weighted overlap between student skills (with proficiency scaling: beginner `0.4`, intermediate `0.7`, advanced `1.0`) and career required/preferred skills using Pandas/NumPy vectorized matrices.
  - **Interest Compatibility (30%):** Cosine similarity between normalized student assessment domain vector and career domain profile vector.
  - **Education Compatibility (20%):** Deterministic tier/branch mapping against career entry expectations (`class_10`/`12`, `diploma`, `undergraduate`, `postgraduate`, `graduate_fresher`).
  - **Outputs:** Normalized `0–100` score, matched skills, missing skills, human-readable explanation reasons, dataset version tag, and reproducible snapshot persisted in PostgreSQL.
- **Experimental ML Pipeline (`backend/app/ml/experimental/`):**
  - Strictly offline Scikit-learn pipeline (e.g., TF-IDF + LogisticRegression / RandomForest / GradientBoosting trained on open or synthetic benchmark datasets) evaluated via stratified k-fold cross-validation (`F1`, `NDCG@k`, `Precision@k`).
  - Explicitly separated from production; never represented as live production ML until validated on real labelled outcomes.

### 6.2 AI Career Assistant (`backend/app/integrations/llm/`)
- **Server-Side Abstraction:** `LLMProvider` base class with `GeminiProvider` (default), `OpenAICompatibleProvider` (fallback), and `RulesFallbackProvider` (deterministic template + knowledge-base assistant).
- **Privacy & Consent Gate:** Student profile and target career context are injected into prompts **only** when `ai_data_consent == true` and minimized to non-PII fields (no email, phone, address, or raw institution identifiers).
- **Transparency:** Every assistant message records `provider_used` and `is_fallback` so the UI always displays accurate AI disclaimers and clearly labels rules-based demo mode.

### 6.3 Resume Analyser (`backend/app/services/resume_service.py`)
- **Extraction:** `PyMuPDF` (`fitz`) extracts text from validated PDFs (`<= 5 MB`, `%PDF-` magic header check).
- **Analysis:** `spaCy` + curated canonical skill dictionary extracts skills, education indicators, and project sections, computing transparent keyword overlap against target careers and concrete improvement suggestions.
- **Honesty Guardrail:** Displays structured keyword/skill alignment metrics rather than claiming to replicate proprietary employer ATS scores.
- **Retention:** Ephemeral in-memory/temp file deleted immediately after extraction unless the student explicitly opts to archive the PDF in private S3/MinIO storage.

---

## 7. Scalability, Security & Operational Risks

| Risk | Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **External Job API Quotas / Outages** | Stale job feed or failed syncs | Celery scheduled syncs with exponential backoff, per-provider circuit breakers, stale-data timestamps shown in UI, PostgreSQL serves cached jobs seamlessly. |
| **Cross-Origin Auth Cookie Issues (Vercel + Render)** | Refresh token rejected on mobile/Safari ITP | Prefer shared parent-domain subdomains (`app.` & `api.`) with `SameSite=Lax; HttpOnly; Secure`; document `SameSite=None` + Origin/CSRF verification fallback. |
| **Minor (13–17) Data Privacy Exposure** | Legal/ethical compliance breach | Minimum age 13+ check, private-by-default profiles, opt-in LLM data consent, PII stripping in LLM prompts, ephemeral resume deletion by default. |
| **Malicious PDF Upload (DoS / Exploit)** | Worker memory exhaustion or parser crash | Strict 5 MB limit, MIME + `%PDF-` magic byte verification, page-count cap, isolated worker execution timeout, immediate temp-file cleanup. |
| **LLM Cost Spikes or Prompt Injection** | Unbounded API spend or off-topic output | Per-user Redis rate limits, max context/output token caps, system-prompt hardening, automatic fallback to rules-based mode on quota errors. |
| **Recommendation Cold Start / Bias** | Poor career suggestions for sparse profiles | Graceful handling of missing values (assessment-weighted fallback when skills are empty), transparent score breakdown, feedback collection loop. |
