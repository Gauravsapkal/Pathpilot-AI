# PathPilot AI — API Contracts

> **Base URL:** `/api/v1`  
> **Serialization:** JSON (`application/json`, UTF-8)  
> **Versioning:** URI-based (`/api/v1/...`), backward-compatible within v1.

---

## 1. Standard Response & Error Envelope

### Success (Single Resource)
```json
{
  "data": { "...": "..." },
  "meta": { "request_id": "req_01J..." }
}
```

### Success (Paginated Collection)
```json
{
  "data": [ { "...": "..." } ],
  "meta": {
    "request_id": "req_01J...",
    "page": 1,
    "page_size": 20,
    "total_items": 142,
    "total_pages": 8
  }
}
```

### Standard Error (`4xx` / `5xx`)
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable summary",
    "details": [
      { "field": "email", "issue": "Invalid email format" }
    ],
    "request_id": "req_01J..."
  }
}
```

---

## 2. Endpoint Contracts by Phase

### Phase 1: Health & Diagnostics
| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Liveness probe (`status`, `version`, `timestamp`) -> HTTP 200. |
| `GET` | `/api/v1/health/ready` | Public | Readiness probe verifying PostgreSQL and Redis connectivity. |

### Phase 3: Authentication, Authorization & Profiles
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public (Rate-limited) | Register `student` account (requires `age_confirmed: true`). Triggers email verification. |
| `POST` | `/api/v1/auth/verify-email` | Public | Confirm email token and activate full student access. |
| `POST` | `/api/v1/auth/resend-verification` | Public (Rate-limited) | Resend verification email safely (no account enumeration). |
| `POST` | `/api/v1/auth/login` | Public (Rate-limited) | Verify Argon2id password; returns short-lived JWT access token + sets `HttpOnly` refresh cookie. |
| `POST` | `/api/v1/auth/refresh` | Refresh Cookie | Rotates refresh token and issues new access token; revokes token family on reuse. |
| `POST` | `/api/v1/auth/logout` | Auth + Refresh Cookie | Revokes current refresh token and clears cookie. |
| `POST` | `/api/v1/auth/forgot-password` | Public (Rate-limited) | Requests password reset email (uniform generic response). |
| `POST` | `/api/v1/auth/reset-password` | Public | Validates reset token and updates Argon2id hash; revokes active sessions. |
| `GET` | `/api/v1/users/me` | Authenticated | Current user account info, role, verification status, AI consent flag. |
| `PATCH` | `/api/v1/users/me/preferences` | Authenticated | Update AI data consent (`ai_data_consent`) and account preferences. |
| `GET` | `/api/v1/profiles/me` | Verified Student | Fetch own student profile + computed `completion_pct`. |
| `PUT` | `/api/v1/profiles/me` | Verified Student | Create/update student profile fields, skills, proficiencies, projects, preferences. |

### Phase 4: Career Assessment Engine
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/assessments/questions` | Verified Student | Retrieve active structured question bank and options. |
| `POST` | `/api/v1/assessments` | Verified Student | Start a new assessment or return active in-progress session. |
| `PUT` | `/api/v1/assessments/{assessment_id}/responses` | Verified Student (Owner) | Save partial/step responses (`save and resume`). |
| `POST` | `/api/v1/assessments/{assessment_id}/submit` | Verified Student (Owner) | Validate completeness, score deterministically, persist `assessment_results`. |
| `GET` | `/api/v1/assessments/me` | Verified Student | List assessment history and submitted results. |
| `GET` | `/api/v1/assessments/{assessment_id}` | Verified Student (Owner) | Fetch specific assessment responses and result breakdown. |

### Phase 5: Career Catalogue & Recommendations
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/careers` | Public / Auth | Paginated, searchable career catalogue (12+ core roles). |
| `GET` | `/api/v1/careers/{career_id}` | Public / Auth | Full career details: skills, responsibilities, education, resources, related careers. |
| `POST` | `/api/v1/recommendations/generate` | Verified Student | Execute deterministic scoring (50/30/20) on current profile & latest assessment. |
| `GET` | `/api/v1/recommendations/me` | Verified Student | Retrieve latest and historical recommendation runs with explainable reasons. |
| `POST` | `/api/v1/recommendations/feedback` | Verified Student (Owner) | Record student rating/feedback on a recommendation run. |

### Phase 6: Skill Gap Analysis & Learning Roadmaps
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/skill-gaps` | Verified Student | Compare student skills against `?career_ids=...` (supports multi-career comparison). |
| `POST` | `/api/v1/roadmaps/generate` | Verified Student | Generate personalized milestone roadmap for `career_id` & `weekly_hours`. |
| `GET` | `/api/v1/roadmaps/me` | Verified Student | List student's roadmaps with completion percentages. |
| `GET` | `/api/v1/roadmaps/{roadmap_id}` | Verified Student (Owner) | Full milestone and task tree. |
| `PATCH` | `/api/v1/roadmaps/{roadmap_id}/tasks/{task_id}` | Verified Student (Owner) | Toggle task completion; atomically recalculates `completion_pct`. |
| `GET` | `/api/v1/progress/me` | Verified Student | Aggregated dashboard metrics, skill history, and completed projects. |

### Phase 7: Real-Time Job Discovery & Applications
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/jobs` | Verified Student | Search/filter cached jobs (`q`, `location`, `remote_type`, `employment_type`, `experience_level`, `skills`, `salary_min`, `sort`, `page`). |
| `GET` | `/api/v1/jobs/{job_id}` | Verified Student | Job details, source attribution, `last_verified_at`, explainable match score, original `apply_url`. |
| `POST` | `/api/v1/jobs/{job_id}/save` | Verified Student | Save/bookmark a job. |
| `DELETE` | `/api/v1/jobs/{job_id}/save` | Verified Student | Remove saved job. |
| `GET` | `/api/v1/jobs/saved` | Verified Student | List saved jobs. |
| `POST` | `/api/v1/applications` | Verified Student | Create/update manual application status (`saved`, `applied`, `interviewing`, `offer`, `rejected`, `withdrawn`) + notes. |
| `GET` | `/api/v1/applications/me` | Verified Student | List student's tracked applications. |
| `PATCH` | `/api/v1/applications/{application_id}` | Verified Student (Owner) | Update status, date, or notes. |
| `POST` / `GET` | `/api/v1/job-alerts` | Verified Student | Manage saved search alerts. |
| `WS` | `/api/v1/ws/updates` | Authenticated | Push notifications for newly synced jobs, saved-job changes, and application updates. |

### Phase 8: AI Career Assistant & Resume Analyser
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/conversations` | Verified Student (Rate-limited) | Start AI career assistant thread. |
| `GET` | `/api/v1/ai/conversations` | Verified Student | List user's chat threads. |
| `POST` | `/api/v1/ai/conversations/{id}/messages` | Verified Student (Owner, Rate-limited) | Send prompt; uses LLM only if configured & `ai_data_consent=true`, else rules-based demo fallback. |
| `POST` | `/api/v1/resumes/analyze` | Verified Student (Rate-limited) | Upload PDF (`<= 5MB`), extract text via PyMuPDF, analyze skills/gaps, delete raw PDF unless `retain_pdf=true` & consented. |
| `GET` | `/api/v1/resumes/analyses` | Verified Student | List user's resume analysis summaries. |
| `DELETE` | `/api/v1/resumes/analyses/{id}` | Verified Student (Owner) | Delete analysis and any opted-in S3 object. |

### Phase 9: Projects & Interview Preparation
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/projects/recommended` | Verified Student | Recommend projects matched to career goal, skill gaps, and proficiency. |
| `POST` | `/api/v1/projects/student` | Verified Student | Save/start a project (`github_url`, milestones). |
| `PATCH` | `/api/v1/projects/student/{id}` | Verified Student (Owner) | Update progress, milestones, portfolio visibility, or evidence file. |
| `GET` | `/api/v1/interview/questions` | Verified Student | Fetch curated technical/HR questions filtered by career & difficulty. |
| `POST` | `/api/v1/interview/sessions` | Verified Student | Start/submit practice answers and track interview prep progress. |

### Phase 10: Administration & Platform Analytics
| Method | Path | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/admin/analytics/overview` | `admin` / `super_admin` | Real DB-derived platform metrics (students, assessments, careers, skills, jobs, applications, AI usage). |
| `GET` | `/api/v1/admin/students` | `admin` / `super_admin` | Paginated student roster (minimized PII). |
| `PATCH` | `/api/v1/admin/users/{user_id}/role` | `super_admin` only | Promote/demote between `student` and `admin`; writes `audit_logs`. |
| `CRUD` | `/api/v1/admin/careers`, `/skills`, `/questions`, `/resources`, `/projects` | `admin` / `super_admin` | Manage curated catalog data; writes `audit_logs`. |
| `GET` / `PATCH` | `/api/v1/admin/job-sources` | `admin` / `super_admin` | Enable/disable adapters, configure board tokens; writes `audit_logs`. |
| `POST` | `/api/v1/admin/job-sources/{key}/sync` | `admin` / `super_admin` | Trigger manual Celery job sync; writes `audit_logs`. |
| `GET` | `/api/v1/admin/job-sync-logs` | `admin` / `super_admin` | Inspect sync history and provider health. |
| `GET` | `/api/v1/admin/audit-logs` | `admin` / `super_admin` | Read-only filterable audit log stream. |
