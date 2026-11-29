# PathPilot AI — Database Schema & Entity Relationship Diagram

> **Database Engine:** PostgreSQL 16  
> **ORM & Migrations:** SQLAlchemy 2.x + Alembic  
> **Schema Policy:** Every table uses UUID primary keys (or BIGINT for high-volume logs), explicit foreign key constraints, `created_at` / `updated_at` UTC timestamps, and strict Alembic versioned migrations.

---

## 1. Initial Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o| student_profiles : has
    users ||--o{ refresh_tokens : holds
    users ||--o{ email_verification_tokens : receives
    users ||--o{ password_reset_tokens : requests
    users ||--o{ assessments : takes
    users ||--o{ recommendation_runs : receives
    users ||--o{ roadmaps : owns
    users ||--o{ saved_jobs : saves
    users ||--o{ job_applications : tracks
    users ||--o{ job_alerts : configures
    users ||--o{ ai_conversations : chats
    users ||--o{ resume_analyses : uploads
    users ||--o{ student_projects : builds
    users ||--o{ interview_sessions : practices
    users ||--o{ audit_logs : triggers

    student_profiles ||--o{ student_skills : lists
    skills ||--o{ student_skills : referenced_by

    assessments ||--o{ assessment_responses : contains
    assessments ||--o| assessment_results : produces
    assessment_questions ||--o{ assessment_options : offers
    assessment_questions ||--o{ assessment_responses : answered_in

    careers ||--o{ career_skills : requires
    skills ||--o{ career_skills : mapped_to
    careers ||--o{ recommendation_items : ranked_in
    recommendation_runs ||--o{ recommendation_items : includes
    recommendation_runs ||--o{ recommendation_feedback : receives

    careers ||--o{ roadmaps : targets
    roadmaps ||--o{ roadmap_milestones : contains
    roadmap_milestones ||--o{ roadmap_tasks : breaks_into

    job_sources ||--o{ jobs : provides
    job_sources ||--o{ job_sync_logs : records
    jobs ||--o{ saved_jobs : bookmarked_as
    jobs ||--o{ job_applications : applied_for
    jobs ||--o{ job_views : viewed_in

    ai_conversations ||--o{ ai_messages : contains
    projects_catalog ||--o{ student_projects : instantiated_as
    careers ||--o{ interview_questions : has_bank
    interview_sessions ||--o{ interview_answers : records
```

---

## 2. Domain Table Specifications

### 2.1 Identity, Auth & Student Profiles (Phase 3)
| Table | Key Columns | Purpose & Constraints |
| :--- | :--- | :--- |
| `users` | `id (PK, UUID)`, `email (UNIQUE)`, `password_hash`, `role` (`student`, `admin`, `super_admin`), `is_verified`, `is_active`, `age_confirmed`, `ai_data_consent`, `last_login_at` | Core auth account; Argon2id `password_hash`; never exposes public admin signup. |
| `refresh_tokens` | `id (PK)`, `user_id (FK -> users)`, `token_hash (UNIQUE)`, `family_id`, `expires_at`, `revoked_at`, `user_agent`, `ip_hash` | Supports refresh-token rotation and token-reuse family revocation. |
| `email_verification_tokens` | `id (PK)`, `user_id (FK -> users)`, `token_hash (UNIQUE)`, `expires_at`, `used_at` | One-time verification tokens (hashed at rest). |
| `password_reset_tokens` | `id (PK)`, `user_id (FK -> users)`, `token_hash (UNIQUE)`, `expires_at`, `used_at` | Short-lived password reset tokens (hashed at rest). |
| `student_profiles` | `id (PK)`, `user_id (FK UNIQUE -> users)`, `full_name`, `education_level`, `institution`, `branch`, `graduation_year`, `location`, `interests (JSONB)`, `projects (JSONB)`, `experience (JSONB)`, `career_preferences (JSONB)`, `completion_pct` | Private-by-default profile; `completion_pct` calculated server-side. |
| `skills` | `id (PK)`, `slug (UNIQUE)`, `name`, `category`, `aliases (JSONB)`, `is_active` | Canonical skill taxonomy shared across profiles, careers, jobs, and resumes. |
| `student_skills` | `id (PK)`, `profile_id (FK -> student_profiles)`, `skill_id (FK -> skills)`, `proficiency` (`beginner`, `intermediate`, `advanced`), `years_experience` | Unique `(profile_id, skill_id)` constraint. |

### 2.2 Career Assessment Engine (Phase 4)
| Table | Key Columns | Purpose & Constraints |
| :--- | :--- | :--- |
| `assessments` | `id (PK)`, `user_id (FK -> users)`, `status` (`in_progress`, `submitted`), `current_step`, `started_at`, `submitted_at` | Supports save-and-resume across sessions. |
| `assessment_questions` | `id (PK)`, `code (UNIQUE)`, `prompt`, `question_type` (`single_choice`, `multi_select`, `rating_scale`), `domain_weights (JSONB)`, `display_order`, `is_active` | Configurable weights per technical/interest domain. |
| `assessment_options` | `id (PK)`, `question_id (FK -> assessment_questions)`, `label`, `value`, `score_vector (JSONB)`, `display_order` | Structured choices for MCQ/multi-select questions. |
| `assessment_responses` | `id (PK)`, `assessment_id (FK -> assessments)`, `question_id (FK -> assessment_questions)`, `selected_option_ids (JSONB)`, `rating_value`, `updated_at` | Unique `(assessment_id, question_id)`. |
| `assessment_results` | `id (PK)`, `assessment_id (FK UNIQUE -> assessments)`, `user_id (FK -> users)`, `domain_scores (JSONB)`, `top_domains (JSONB)`, `scoring_version` | Reproducible deterministic scoring snapshot. |

### 2.3 Careers & Recommendation Engine (Phase 5)
| Table | Key Columns | Purpose & Constraints |
| :--- | :--- | :--- |
| `careers` | `id (PK)`, `slug (UNIQUE)`, `title`, `description`, `responsibilities (JSONB)`, `min_education_level`, `experience_expectation`, `interest_vector (JSONB)`, `related_career_ids (JSONB)`, `learning_resources (JSONB)`, `project_ideas (JSONB)`, `dataset_version`, `is_active` | Curated career catalog (12+ core roles). |
| `career_skills` | `id (PK)`, `career_id (FK -> careers)`, `skill_id (FK -> skills)`, `requirement_type` (`required`, `preferred`), `target_proficiency`, `weight` | Unique `(career_id, skill_id)` defining target skill expectations. |
| `recommendation_runs` | `id (PK)`, `user_id (FK -> users)`, `assessment_id (FK nullable -> assessments)`, `dataset_version`, `weights_config (JSONB)`, `created_at` | Captures exact inputs/version for reproducible recommendation history. |
| `recommendation_items` | `id (PK)`, `run_id (FK -> recommendation_runs)`, `career_id (FK -> careers)`, `rank`, `total_score`, `skill_score`, `interest_score`, `education_score`, `matched_skills (JSONB)`, `missing_skills (JSONB)`, `explanation (JSONB)` | Explainable breakdown per career; no random scores. |
| `recommendation_feedback` | `id (PK)`, `run_id (FK -> recommendation_runs)`, `user_id (FK -> users)`, `career_id (FK -> careers)`, `rating`, `feedback_text` | Explicit student feedback for future offline ML evaluation. |

### 2.4 Skill Gap & Learning Roadmaps (Phase 6)
| Table | Key Columns | Purpose & Constraints |
| :--- | :--- | :--- |
| `learning_resources` | `id (PK)`, `title`, `url`, `provider`, `resource_type`, `skill_id (FK nullable -> skills)`, `difficulty`, `is_free`, `is_active` | Curated resources managed by admins and linked into roadmaps. |
| `roadmaps` | `id (PK)`, `user_id (FK -> users)`, `career_id (FK -> careers)`, `title`, `weekly_hours`, `completion_pct`, `status` (`active`, `completed`, `archived`) | Personalized student roadmap with ownership check on `user_id`. |
| `roadmap_milestones` | `id (PK)`, `roadmap_id (FK -> roadmaps)`, `order_index`, `title`, `description`, `skills_covered (JSONB)`, `estimated_hours`, `status` | Month/phase milestones (e.g., Month 1: Excel & Statistics). |
| `roadmap_tasks` | `id (PK)`, `milestone_id (FK -> roadmap_milestones)`, `title`, `task_type` (`study`, `practice`, `project`, `prep`), `resource_urls (JSONB)`, `is_completed`, `completed_at` | Granular checklist items driving `completion_pct`. |
| `skill_progress_logs` | `id (PK)`, `user_id (FK -> users)`, `skill_id (FK -> skills)`, `previous_proficiency`, `new_proficiency`, `recorded_at` | Longitudinal skill growth history. |

### 2.5 Real-Time Job Discovery & Applications (Phase 7)
| Table | Key Columns | Purpose & Constraints |
| :--- | :--- | :--- |
| `job_sources` | `id (PK)`, `provider_key (UNIQUE)`, `display_name`, `is_enabled`, `config (JSONB)`, `attribution_text`, `rate_limit_rpm`, `last_sync_at`, `health_status` | Registry for `himalayas`, `greenhouse`, `lever`, `adzuna`. |
| `jobs` | `id (PK)`, `source_id (FK -> job_sources)`, `external_job_id`, `dedup_hash`, `title`, `company`, `location`, `country`, `remote_type` (`remote`, `hybrid`, `onsite`), `employment_type` (`internship`, `full_time`, `contract`), `experience_level`, `description_sanitized`, `required_skills (JSONB)`, `salary_min`, `salary_max`, `salary_currency`, `posted_at`, `apply_url`, `expires_at`, `last_verified_at`, `is_active` | Unique `(source_id, external_job_id)`; indexed for full-text search, `is_active`, `remote_type`, `employment_type`, `posted_at`. |
| `job_sync_logs` | `id (PK)`, `source_id (FK -> job_sources)`, `status` (`success`, `partial`, `failed`), `fetched_count`, `inserted_count`, `updated_count`, `expired_count`, `error_summary`, `started_at`, `finished_at` | Operational audit of background Celery syncs. |
| `saved_jobs` | `id (PK)`, `user_id (FK -> users)`, `job_id (FK -> jobs)`, `created_at` | Unique `(user_id, job_id)`. |
| `job_views` | `id (PK)`, `user_id (FK nullable -> users)`, `job_id (FK -> jobs)`, `viewed_at` | Engagement telemetry for analytics. |
| `job_applications` | `id (PK)`, `user_id (FK -> users)`, `job_id (FK -> jobs)`, `status` (`saved`, `applied`, `interviewing`, `offer`, `rejected`, `withdrawn`), `applied_at`, `notes` | Self-reported manual tracker; never claims employer submission confirmation. |
| `job_alerts` | `id (PK)`, `user_id (FK -> users)`, `keywords`, `location`, `remote_type`, `frequency`, `is_active` | Saved search alert preferences. |

### 2.6 AI Assistant, Resume Analyser, Projects, Interview Prep & Audit (Phases 8–10)
| Table | Key Columns | Purpose & Constraints |
| :--- | :--- | :--- |
| `ai_conversations` | `id (PK)`, `user_id (FK -> users)`, `title`, `career_id (FK nullable -> careers)`, `used_profile_context` | User-owned AI chat threads. |
| `ai_messages` | `id (PK)`, `conversation_id (FK -> ai_conversations)`, `role` (`user`, `assistant`), `content`, `provider_used`, `is_fallback`, `tokens_used`, `created_at` | Persists chat history + transparency metadata. |
| `resume_analyses` | `id (PK)`, `user_id (FK -> users)`, `target_career_id (FK nullable -> careers)`, `file_name`, `storage_key (nullable)`, `extracted_skills (JSONB)`, `extracted_education (JSONB)`, `extracted_projects (JSONB)`, `missing_keywords (JSONB)`, `suggestions (JSONB)`, `pdf_retained` | `storage_key` is `NULL` and `pdf_retained = false` unless student explicitly opts in. |
| `projects_catalog` | `id (PK)`, `career_id (FK -> careers)`, `title`, `problem_statement`, `description`, `technologies (JSONB)`, `difficulty`, `estimated_hours`, `milestones (JSONB)`, `resources (JSONB)`, `is_active` | Curated project bank. |
| `student_projects` | `id (PK)`, `user_id (FK -> users)`, `project_id (FK nullable -> projects_catalog)`, `title`, `status` (`saved`, `in_progress`, `completed`), `github_url`, `evidence_storage_key`, `completed_milestones (JSONB)`, `is_portfolio_visible` | Student project & portfolio tracker. |
| `interview_questions` | `id (PK)`, `career_id (FK nullable -> careers)`, `category` (`technical`, `hr`, `behavioral`), `difficulty`, `question_text`, `guidance_points (JSONB)`, `is_active` | Curated interview question banks. |
| `interview_sessions` & `interview_answers` | `session_id`, `user_id`, `career_id`, `question_id`, `answer_text`, `self_rating`, `feedback` | Practice session tracking. |
| `audit_logs` | `id (PK, BIGSERIAL)`, `actor_user_id (FK -> users)`, `action`, `resource_type`, `resource_id`, `changes (JSONB)`, `ip_hash`, `created_at` | Append-only administrative audit log (no update/delete APIs). |
