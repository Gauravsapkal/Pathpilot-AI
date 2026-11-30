# PathPilot AI — Project Context

> **Tagline:** Your Skills. Your Potential. Your Career.  
> **Product Type:** AI-Powered Student Career Development Platform  
> **Current Phase:** Upgrade Phase D — Student-Side TPO Opportunity Integration & Eligibility Notifications (Complete — Awaiting Approval for Phase E)  
> **Last Updated:** 2026-11-30

---

## 1. Product Identity & Mission

PathPilot AI helps school students (age 13+), diploma students, undergraduates, and graduates/freshers discover suitable career paths, identify concrete skill gaps, follow personalized learning roadmaps, explore genuine job opportunities, analyze resumes, and prepare for employment.

### Target Audience & Regional Focus
- **Primary Focus:** India-first (`Class 10`, `Class 12`, `Diploma`, `Undergraduate`, `Postgraduate`, `Graduate / Fresher`) with global remote job support.
- **Salary & Localization:** Support `INR` and `USD` display where provided by job sources; never fabricate salary estimates.

---

## 2. User Roles & Permissions

| Role | Code | Description | Access Boundaries |
| :--- | :--- | :--- | :--- |
| **Student** | `student` | Primary learner/job-seeker (age 13+, email-verified). | Owns profile, assessments, recommendations, roadmaps, saved jobs, applications, resume analyses, AI chat, and portfolio. Zero access to TPO or admin APIs or other students' data. |
| **Training & Placement Officer** | `tpo` | College/institution placement coordinator (`/tpo/register` + admin approval or admin invitation). | Manages own institutional profile and campus placement opportunities once approved by an Admin. Zero access to admin APIs or other TPOs' opportunities. |
| **Administrator** | `admin` | Platform operator/content curator (created only via CLI/seed or Super Admin). | Manages careers, skills, assessment bank, resources, projects, job providers, sync triggers, TPO approvals/invitations, and platform analytics. Cannot manage Super Admins or delete audit logs. |
| **Super Administrator** | `super_admin` | Root platform governance role. | Full administrative permissions including user role management (`student` <-> `admin`), admin account provisioning/deactivation, and system-level configuration. |

> **Rule:** Public registration creates `student` accounts only. Administrative roles are never exposed on public signup endpoints.

---

## 3. Core vs. Optional Features

### Core Features (Phases 1–11)
1. **Authentication & Student Profiles (Phase 3):** Argon2id auth, email verification gate, JWT access + HttpOnly refresh token rotation, structured student profile with completion score.
2. **Career Assessment Engine (Phase 4):** Multi-format questionnaire (MCQ, multi-select, rating scale), save/resume persistence, configurable deterministic scoring.
3. **Career Recommendation Engine (Phase 5):** Deterministic weighted scoring (50% skills, 30% interests, 20% education) across 12+ curated careers with explainable match reasons and missing-skill deltas; separate experimental Scikit-learn evaluation pipeline.
4. **Skill Gap Analysis & Learning Roadmaps (Phase 6):** Multi-career comparison, prioritized missing skills, milestone-based study roadmaps tailored to weekly study hours, persistent progress tracking.
5. **Real-Time Job Discovery & Application Tracking (Phase 7):** Server-side provider adapters (Himalayas, Greenhouse, Lever, Adzuna), Celery/Redis background sync, deduplication, personalized job matching, saved jobs, manual application tracker, WebSocket notifications.
6. **AI Career Assistant & Resume Analyser (Phase 8):** Consent-gated server-side LLM adapter (Gemini default, OpenAI-compatible fallback) + clearly labelled rules-based demo fallback; PyMuPDF + spaCy/structured resume extraction with ephemeral PDF handling by default.
7. **Projects & Interview Preparation (Phase 9):** Skill-gap-driven project recommendations, portfolio evidence links, curated technical & HR interview prep banks.
8. **Admin Portal & Analytics (Phase 10):** Content CRUD, job sync monitoring, AI usage metrics, and immutable audit logging.

### Optional / Post-MVP Enhancements (Deferred Beyond Phase 11)
- OAuth2 social login (Google/GitHub) in addition to email/password.
- Institution/college cohort dashboards for campus placement cells.
- Multi-language UI localization (Hindi and regional languages).
- Validated production ML ranking model (only after sufficient real labelled student-outcome feedback and offline evaluation).

---

## 4. Non-Negotiable Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, Shadcn UI, React Router, TanStack Query, React Hook Form, Zod, Lucide Icons, Recharts |
| **Backend API** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.x (async/sync), Alembic, Uvicorn |
| **Database & Cache** | PostgreSQL 16, Redis 7 |
| **Background Workers** | Celery (scheduled job sync, email dispatch, cleanup tasks) |
| **Data & ML** | Pandas, NumPy, Scikit-learn, PyMuPDF (`fitz`), spaCy |
| **Testing & QA** | Pytest, Playwright (E2E), Ruff / mypy / ESLint / TypeScript `tsc` |
| **Infrastructure** | Docker, Docker Compose, S3-compatible private storage (MinIO dev / S3 or R2 prod), Mailpit (dev email) |

---

## 5. Development Phases & Dependencies

| Phase | Name | Depends On | Status |
| :--- | :--- | :--- | :--- |
| **Phase 0** | Product Discovery & System Architecture | — | **Complete (Approved)** |
| **Phase 1** | Project Foundation & Environment Setup | Phase 0 | **Complete (Approved)** |
| **Phase 2** | Premium UI/UX & Design System | Phase 1 | **Complete (Approved)** |
| **Phase 3** | Authentication, Authorization & Student Profiles | Phase 1, Phase 2 | **Complete (Approved)** |
| **Phase 4** | Career Assessment Engine | Phase 3 | **Complete (Approved)** |
| **Phase 5** | Python AI Career Recommendation Engine | Phase 3, Phase 4 | **Complete (Approved)** |
| **Phase 6** | Skill Gap Analysis & Learning Roadmap | Phase 5 | **Complete (Approved)** |
| **Phase 7** | Real-Time Job Discovery & External Job APIs | Phase 3, Phase 5 | **Complete (Approved)** |
| **Phase 8** | AI Career Assistant & Resume Analyser | Phase 3, Phase 5, Phase 6 | **Complete (Approved)** |
| **Phase 9** | Project Recommendations & Employment Prep | Phase 5, Phase 6 | **Complete (Approved)** |
| **Phase 10** | Administration & Platform Analytics | Phases 3–9 | **Complete (Approved)** |
| **Phase 11** | Production Hardening, Testing & Deployment | Phase 10 | **Complete (Verified)** |

---

## 6. Repository Status & Existing Functionality

- **Current State:** Upgrade Phase D (Student Discovery Integration for "Posted by TPO" Opportunities, Branch/Degree/Batch Eligibility Matching, External Apply Click Separation from Confirmed Applications, Persistent In-App & Email Eligibility Notifications with Preferences & Deduplication) is complete and verified via Pytest (`38/38`), Ruff, Mypy (`101` files), Alembic SQL DDL (`0012_phase_d_notifications`), ESLint, TypeScript (`tsc -b`), Vite production build, and Playwright Chromium route checks (`PLAYWRIGHT_PHASE_D_UI_OK`).
- **Existing Functionality (Must Remain Unchanged):**
  - FastAPI `/api/v1/health` and `/api/v1/health/ready` endpoints with structured JSON envelopes, request-ID middleware, and CORS allowlist.
  - Argon2id auth, JWT in-memory access tokens, rotating `HttpOnly` refresh cookies with reuse revocation, email verification gate, password reset, Redis/fallback rate limiting, and server-side RBAC (`student`, `admin`, `super_admin`).
  - Student profile CRUD (`GET/PUT /api/v1/profiles/me`) with canonical skills and server-computed `completion_pct` plus skill progression logging (`skill_progress_logs`).
  - Career Assessment Engine (`/api/v1/assessments/*` and `/assessment` UI): 10-question configurable bank, save-and-resume persistence, deterministic domain scoring (`v1.0`), and assessment history.
  - Career Catalogue & Deterministic Recommendation Engine (`/api/v1/careers/*`, `/api/v1/recommendations/*`, `/careers`, `/dashboard`): 12 seeded careers, 50/30/20 weighted match scoring, explainable breakdown, feedback persistence, and isolated experimental ML benchmark pipeline (`app/ml/experimental/`).
  - Skill Gap Analysis, Personalized Roadmaps & Progress Tracking (`/api/v1/skill-gaps`, `/api/v1/roadmaps/generate`, `/api/v1/roadmaps/me`, `/api/v1/roadmaps/{roadmap_id}`, `/api/v1/roadmaps/{roadmap_id}/tasks/{task_id}`, `/api/v1/progress/me`, `/skill-gaps`, `/roadmap`, `/dashboard`): 1–3 career skill gap comparison, PostgreSQL-persisted milestone roadmaps with verified resources, atomic task completion recalculation, ownership enforcement, and live dashboard metrics.
  - Real-Time Job Discovery, Sync & Application Tracking (`/api/v1/jobs/*`, `/api/v1/applications/*`, `/api/v1/job-alerts/*`, `WS /api/v1/ws/updates`, `/jobs`): Server-side Himalayas/Greenhouse/Lever/Adzuna adapters with HTML XSS sanitization and cross-source deduplication, Celery worker + beat background sync, transparent skill-based job matching, saved jobs, self-reported application tracker, job alerts, and live Redis Pub/Sub WebSocket notifications.
  - AI Career Assistant & Resume Analyser (`/api/v1/ai/conversations*`, `/api/v1/resumes/*`, `/assistant`, `/resume`): Consent-gated LLM abstraction (`GeminiProvider`, `OpenAICompatibleProvider`, `RulesFallbackProvider`) with PII-stripped prompts, rate-limited endpoints (`20/hr` chat, `10/hr` PDF analysis), PyMuPDF + spaCy resume extraction, ephemeral default processing, and optional private S3 retention.
  - Project Recommendations, Portfolio Tracker & Interview Prep (`/api/v1/projects/*`, `/api/v1/interview/*`, `/projects`, `/interview-prep`): 13 curated projects across all 12 careers matched to career goals and skill gaps, milestone/GitHub/evidence portfolio tracking integrated with `progress/me`, and 20 technical/HR/behavioral interview questions with rubric-checked practice sessions.
  - Administration & Platform Analytics (`/api/v1/admin/*`, `/admin`): Live PostgreSQL platform metrics and career demand chart, minimized-PII student roster, `super_admin` role management, careers/skills/resources/projects/questions CRUD, external job provider controls + manual sync triggers, and append-only `audit_logs`.
- **Documentation Index:**
  - [Architecture](file:///e:/GitHub%20Projects/PathpailotAi/docs/architecture.md)
  - [Database Schema](file:///e:/GitHub%20Projects/PathpailotAi/docs/database-schema.md)
  - [API Contracts](file:///e:/GitHub%20Projects/PathpailotAi/docs/api-contracts.md)
  - [Security Architecture](file:///e:/GitHub%20Projects/PathpailotAi/docs/security.md)
  - [Architecture Decision Records](file:///e:/GitHub%20Projects/PathpailotAi/docs/decisions.md)
  - [Deployment Architecture](file:///e:/GitHub%20Projects/PathpailotAi/docs/deployment.md)
  - [Development Progress](file:///e:/GitHub%20Projects/PathpailotAi/docs/progress.md)
