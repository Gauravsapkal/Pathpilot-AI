# PathPilot AI — Security & Privacy Architecture

> **Classification:** Core Engineering Standard  
> **Scope:** Authentication, RBAC, Student Privacy (13+), File Uploads, External APIs, Secrets, Auditability.

---

## 1. Authentication & Session Security

- **Password Hashing:** `Argon2id` via `argon2-cffi` / `pwdlib` with explicit memory, time, and parallelism parameters. Passwords are never logged or stored in plaintext. Minimum password policy enforced via Pydantic + Zod (10+ chars, mixed complexity check, max length bounded to prevent hash DoS).
- **Access Tokens:** Short-lived JWT (`15 minutes`, HS256 or RS256 with strong runtime secret from env) stored **only in React in-memory state** — never in `localStorage` or `sessionStorage`.
- **Refresh Tokens:** Opaque high-entropy tokens stored **hashed (SHA-256)** in PostgreSQL (`refresh_tokens`) and delivered via `HttpOnly`, `Secure` (in HTTPS/prod), `SameSite=Lax` (or `SameSite=None; Secure` for cross-site deployments with strict Origin validation) cookies scoped to `/api/v1/auth`.
- **Token Rotation & Reuse Detection:** Every `/auth/refresh` revokes the presented token and issues a new one in the same `family_id`. Reuse of an already-revoked token immediately revokes the entire `family_id` and forces re-authentication.
- **Email Verification Gate:** Newly registered `student` accounts must confirm email ownership via single-use hashed tokens before accessing protected student APIs.
- **No Public Admin Signup:** `/api/v1/auth/register` unconditionally assigns `role = "student"`. Admin accounts are provisioned only via secure CLI/seed scripts or `super_admin` role-management endpoints.

---

## 2. Authorization & Data Ownership

- **Server-Side RBAC:** FastAPI dependency guards (`get_current_user`, `require_verified_student`, `require_roles("admin", "super_admin")`, `require_roles("super_admin")`) execute on every protected route.
- **Object-Level Ownership (IDOR Prevention):** Every query and mutation on profiles, assessments, recommendations, roadmaps, saved jobs, applications, AI threads, resume analyses, and projects filters explicitly by `resource.user_id == current_user.id`.
- **Consistent 404/403 Behavior:** Unauthorized cross-user access is rejected cleanly without leaking existence of other students' records.

---

## 3. Minor & Student Data Privacy Guardrails

- **Minimum Age Attestation:** Registration requires `age_confirmed = true` (13+ eligibility).
- **Private by Default:** No public student profiles, leaderboards, or searchable student directories exist.
- **AI Data Minimization & Consent:** External LLM requests require `user.ai_data_consent == true`. Even with consent, prompts strip direct PII (`email`, `full_name`, `institution`, exact `location` street/city if unnecessary) and transmit only skills, education tier, and target career context.
- **Ephemeral Resume Processing:** Uploaded PDFs are processed in memory/ephemeral temp files and purged immediately after text extraction unless the student explicitly enables retention in private S3-compatible storage.

---

## 4. Input Validation, Injection & XSS Defense

- **SQL Injection:** 100% parameterized SQLAlchemy 2 ORM/Core queries; raw string SQL interpolation is prohibited.
- **XSS & Sanitization:** External job descriptions (HTML from Greenhouse/Lever/Himalayas) are sanitized server-side (e.g., `bleach` / `nh3` allowlist) before storage/rendering. React escapes all dynamic text by default; `dangerouslySetInnerHTML` is forbidden on unsanitized strings.
- **CSRF & CORS:** Strict `ALLOWED_ORIGINS` allowlist (never `*` with credentials). Cookie-authenticated auth endpoints verify `Origin`/`Referer` headers against `ALLOWED_ORIGINS`.
- **Security Headers:** Reverse proxy / FastAPI middleware sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and strict CSP on frontend hosting.

---

## 5. Rate Limiting & Abuse Prevention

Redis-backed sliding-window rate limits enforced per IP and per User ID:
- `/api/v1/auth/login`, `/register`, `/forgot-password`, `/resend-verification`: strict burst + sustained limits (e.g., `5/min` per IP/email key) with uniform non-enumerating responses.
- `/api/v1/ai/*` and `/api/v1/resumes/analyze`: per-user rate caps (`20/hour` AI messages, `10/hour` PDF uploads) to control compute and LLM spend.
- Global API rate limit fallback to protect database and worker queues.

---

## 6. File Upload Security

- **Allowed Types:** `.pdf` for resumes; `.png`/`.jpg`/`.webp`/`.pdf` (strictly allowlisted) for optional project evidence.
- **Validation Pipeline:** Check `Content-Length` (`<= 5 MB`), inspect actual file magic bytes (`%PDF-` for PDFs), validate page count bounds in PyMuPDF, reject encrypted/corrupted archives, generate UUID object keys (never trust client filenames in filesystem/S3 paths).
- **Private Storage:** S3/MinIO buckets block all public access; downloads occur only via short-lived pre-signed URLs after verifying `user_id` ownership.

---

## 7. Secrets Management, Logging & Audit Trail

- **Secrets:** Stored exclusively in environment variables (`.env` locally, gitignored; platform secret managers in production). `.env.example` contains placeholder keys only.
- **Safe Logging:** Structured JSON logs mask `Authorization`, `Cookie`, passwords, tokens, and API keys.
- **Immutable Audit Logs:** Every administrative action (role changes, catalog edits, provider toggles, manual job syncs) records `actor_user_id`, `action`, `resource_type`, `resource_id`, sanitized `changes` diff, `ip_hash`, and `created_at` in `audit_logs`.

---

## 8. Database Backup & Recovery Strategy

- Automated daily PostgreSQL snapshots in managed production + PITR.
- Pre-migration backup checkpoint before destructive or complex Alembic upgrades.
- Documented `pg_dump` / `pg_restore` verification procedure tested during Phase 11.
