import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.career import Career
from app.models.prep import InterviewQuestion, ProjectCatalog
from app.services.career_seed import ensure_default_careers

_PREP_SEED_LOCK = threading.Lock()

CURATED_PROJECTS: list[dict[str, Any]] = [
    {
        "career_slug": "data-analyst",
        "slug": "retail-cohort-sql-kpi-dashboard",
        "title": "Retail Cohort & Churn SQL Dashboard",
        "problem_statement": (
            "E-commerce teams lose repeat buyers silently; compute monthly retention cohorts "
            "and SKU margin trends from raw transaction tables."
        ),
        "description": (
            "Clean multi-table sales CSVs in Python/Pandas, load into PostgreSQL, author window "
            "function queries for 90-day cohort retention, and publish an interactive KPI view."
        ),
        "technologies": ["SQL", "Python", "Pandas", "Excel", "Data Visualization"],
        "difficulty": "beginner",
        "estimated_hours": 14,
        "milestones": [
            "Audit nulls, duplicate orders, and date parsing in Pandas",
            "Write SQL CTE & window-function cohort retention queries",
            "Create visual cohort heatmap & category margin breakdown",
            "Publish README with data dictionary and 3 business takeaways",
        ],
        "resources": [
            {"title": "PostgreSQL Window Functions", "url": "https://www.postgresql.org/docs/current/tutorial-window.html"},
            {"title": "Pandas User Guide", "url": "https://pandas.pydata.org/docs/user_guide/index.html"},
        ],
    },
    {
        "career_slug": "data-analyst",
        "slug": "ab-test-funnel-evaluator",
        "title": "Product Onboarding A/B Test & Funnel Analyzer",
        "problem_statement": (
            "Product managers need statistically sound sign-off before shipping checkout UI."
        ),
        "description": (
            "Design hypothesis tests (chi-square / two-proportion z-test) on funnel drop-offs, "
            "check sample ratio mismatch, and build confidence-interval visuals."
        ),
        "technologies": ["Statistics", "Python", "SQL", "Power BI", "Data Visualization"],
        "difficulty": "intermediate",
        "estimated_hours": 18,
        "milestones": [
            "Compute conversion steps and segment splits in SQL",
            "Run hypothesis tests and p-value power checks in Python",
            "Summarize recommendation memo with confidence intervals",
        ],
        "resources": [
            {"title": "SciPy Stats Reference", "url": "https://docs.scipy.org/doc/scipy/reference/stats.html"}
        ],
    },
    {
        "career_slug": "python-developer",
        "slug": "async-cli-log-profiler",
        "title": "Structured Log Analyzer & CLI Profiler",
        "problem_statement": (
            "Engineering teams need fast CLI summaries of slow HTTP endpoints and error spikes."
        ),
        "description": (
            "Build a typed Python CLI package with JSON log streaming, percentile latency "
            "(p50/p95/p99), and comprehensive Pytest coverage."
        ),
        "technologies": ["Python", "Git", "Linux", "SQL"],
        "difficulty": "beginner",
        "estimated_hours": 12,
        "milestones": [
            "Implement streaming parser & typed dataclass aggregators",
            "Persist summary snapshots to SQLite/PostgreSQL",
            "Write parameterized Pytest fixtures and GitHub Actions CI",
        ],
        "resources": [{"title": "Python Docs", "url": "https://docs.python.org/3/"}],
    },
    {
        "career_slug": "backend-developer",
        "slug": "rate-limited-url-shortener-api",
        "title": "Rate-Limited FastAPI URL Shortener & Analytics Service",
        "problem_statement": (
            "High-traffic links need sub-20ms redirects, Redis throttling, and click metrics."
        ),
        "description": (
            "Architect a FastAPI + PostgreSQL + Redis backend with collision-free short codes, "
            "sliding-window rate limiting, Alembic migrations, and Docker Compose packaging."
        ),
        "technologies": ["Python", "FastAPI", "SQL", "REST APIs", "Docker", "System Design"],
        "difficulty": "intermediate",
        "estimated_hours": 20,
        "milestones": [
            "Design normalized SQLAlchemy schema & Alembic migration",
            "Implement FastAPI endpoints with Pydantic validation & Redis throttling",
            "Containerize with Docker Compose and verify Pytest integration tests",
        ],
        "resources": [{"title": "FastAPI Docs", "url": "https://fastapi.tiangolo.com/"}],
    },
    {
        "career_slug": "frontend-developer",
        "slug": "accessible-design-system-kanban",
        "title": "Keyboard-Accessible Job & Task Kanban Board",
        "problem_statement": (
            "Many task boards fail keyboard users and mobile screens during fast state updates."
        ),
        "description": (
            "Build a React + TypeScript + Tailwind board featuring keyboard drag/move controls, "
            "optimistic updates, filter persistence, and WCAG AA contrast validation."
        ),
        "technologies": ["TypeScript", "React", "JavaScript", "HTML/CSS", "Git"],
        "difficulty": "beginner",
        "estimated_hours": 15,
        "milestones": [
            "Build reusable accessible Card, Modal, and Filter components",
            "Add full keyboard column switching and ARIA live status notices",
            "Write Playwright E2E mobile + keyboard regression tests",
        ],
        "resources": [{"title": "React Documentation", "url": "https://react.dev/"}],
    },
    {
        "career_slug": "software-developer",
        "slug": "campus-event-booking-system",
        "title": "Campus Event & Seat Reservation Full-Stack App",
        "problem_statement": (
            "Student clubs struggle with double-booked seats and manual RSVP spreadsheets."
        ),
        "description": (
            "Create a transactional reservation system preventing overselling with row-level DB "
            "constraints, role-based organizer controls, and responsive registration flows."
        ),
        "technologies": ["Python", "SQL", "REST APIs", "React", "Git"],
        "difficulty": "intermediate",
        "estimated_hours": 22,
        "milestones": [
            "Model events, capacities, and unique user registrations in PostgreSQL",
            "Build atomic seat booking endpoint with race-condition unit tests",
            "Wire clean frontend calendar & ticket confirmation view",
        ],
        "resources": [{"title": "MDN Web Docs", "url": "https://developer.mozilla.org/"}],
    },
    {
        "career_slug": "data-scientist",
        "slug": "customer-churn-calibrated-classifier",
        "title": "Calibrated Customer Churn Predictor with Feature Importance",
        "problem_statement": (
            "Raw churn probabilities often misrank retention budgets without proper calibration."
        ),
        "description": (
            "Train and cross-validate Scikit-learn pipelines on public telecom churn data, compare "
            "PR-AUC vs ROC-AUC, calibrate probabilities, and document leakage safeguards."
        ),
        "technologies": ["Python", "Pandas", "NumPy", "Scikit-learn", "Statistics"],
        "difficulty": "intermediate",
        "estimated_hours": 20,
        "milestones": [
            "Run EDA & stratified train/test split without target leakage",
            "Benchmark LogisticRegression vs HistGradientBoosting via k-fold CV",
            "Evaluate calibration curve & write clear model card",
        ],
        "resources": [{"title": "Scikit-learn User Guide", "url": "https://scikit-learn.org/stable/user_guide.html"}],
    },
    {
        "career_slug": "ai-ml-engineer",
        "slug": "document-rag-eval-harness",
        "title": "Grounded Q&A Retriever with Evaluation Benchmark",
        "problem_statement": (
            "LLM assistants hallucinate without grounded citation retrieval and eval checks."
        ),
        "description": (
            "Build a chunking + TF-IDF/embedding hybrid retriever over course notes with grounded "
            "citations and an automated Recall@k evaluation suite."
        ),
        "technologies": ["Python", "Machine Learning", "Prompt Engineering", "FastAPI", "PyTorch"],
        "difficulty": "advanced",
        "estimated_hours": 24,
        "milestones": [
            "Chunk markdown/PDF documents preserving section headers",
            "Implement hybrid retrieval + citation verification harness",
            "Expose FastAPI query endpoint with latency & Recall@5 metrics",
        ],
        "resources": [{"title": "PyTorch Tutorials", "url": "https://pytorch.org/tutorials/"}],
    },
    {
        "career_slug": "cloud-engineer",
        "slug": "terraform-vpc-container-blueprint",
        "title": "Least-Privilege Cloud VPC & Container Blueprint",
        "problem_statement": (
            "Manual cloud console clicks cause configuration drift and overly permissive IAM roles."
        ),
        "description": (
            "Author reusable Terraform modules defining private subnets, least-privilege IAM, "
            "encrypted object storage, and automated plan checks."
        ),
        "technologies": ["Terraform", "AWS", "Linux", "Docker", "Networking"],
        "difficulty": "intermediate",
        "estimated_hours": 18,
        "milestones": [
            "Structure modular VPC, security groups, and IAM policies in Terraform",
            "Validate configuration with `terraform validate` and cost notes",
            "Document architecture diagram and disaster-recovery runbook",
        ],
        "resources": [{"title": "Terraform Docs", "url": "https://developer.hashicorp.com/terraform/docs"}],
    },
    {
        "career_slug": "devops-engineer",
        "slug": "zero-downtime-cicd-pipeline",
        "title": "Multi-Stage Docker & GitHub Actions CI/CD Pipeline",
        "problem_statement": (
            "Teams waste hours on broken local-to-prod builds and missing automated quality gates."
        ),
        "description": (
            "Automate lint, typecheck, Pytest/Playwright checks, non-root Docker builds, "
            "and health-check rollouts using GitHub Actions and Kubernetes manifests."
        ),
        "technologies": ["Docker", "CI/CD", "Linux", "Kubernetes", "Git"],
        "difficulty": "intermediate",
        "estimated_hours": 16,
        "milestones": [
            "Harden non-root Dockerfile with multi-stage caching",
            "Configure automated lint + test workflow with artifact caching",
            "Author Kubernetes Deployment with readiness/liveness probes",
        ],
        "resources": [{"title": "Kubernetes Basics", "url": "https://kubernetes.io/docs/tutorials/"}],
    },
    {
        "career_slug": "cybersecurity-analyst",
        "slug": "owasp-api-audit-lab",
        "title": "OWASP API Top 10 Security Audit & Log Detector",
        "problem_statement": (
            "Junior backends commonly expose object-level authorization and brute-force gaps."
        ),
        "description": (
            "Inspect auth/IDOR patterns in a sample API, write a Python log anomaly detector "
            "for credential stuffing spikes, and document CVSS-style remediation steps."
        ),
        "technologies": ["Cybersecurity", "Linux", "Networking", "Python"],
        "difficulty": "beginner",
        "estimated_hours": 14,
        "milestones": [
            "Analyze sample HTTP access logs for 401/403 brute-force bursts",
            "Verify IDOR and XSS sanitization defenses with reproducible tests",
            "Deliver executive security assessment checklist",
        ],
        "resources": [{"title": "OWASP Top 10", "url": "https://owasp.org/www-project-top-ten/"}],
    },
    {
        "career_slug": "network-engineer",
        "slug": "dns-http-latency-probe",
        "title": "Multi-Hop DNS, TLS & Packet Diagnostics Toolkit",
        "problem_statement": (
            "Intermittent outages require pinpointing DNS resolution vs TLS vs routing delays."
        ),
        "description": (
            "Build a Linux + Python network diagnostics utility recording DNS lookup timing, TCP "
            "handshake latency, TLS certificate expiry, and subnet routing checks."
        ),
        "technologies": ["Networking", "Linux", "Python", "Git"],
        "difficulty": "beginner",
        "estimated_hours": 12,
        "milestones": [
            "Implement socket TCP/DNS/TLS timing probes in Python",
            "Export structured latency metrics and alert thresholds",
            "Document OSI-layer troubleshooting playbook",
        ],
        "resources": [{"title": "Cloudflare Learning Center", "url": "https://www.cloudflare.com/learning/"}],
    },
    {
        "career_slug": "business-analyst",
        "slug": "saas-unit-economics-model",
        "title": "SaaS Funnel, CAC/LTV & Operations Requirements Pack",
        "problem_statement": (
            "Growing teams need clear PRDs and unit-economics models before new pricing tiers."
        ),
        "description": (
            "Model customer acquisition cost, payback period, and cohort churn in Excel/SQL, "
            "paired with user stories, acceptance criteria, and stakeholder KPI definitions."
        ),
        "technologies": ["SQL", "Excel", "Power BI", "Data Visualization"],
        "difficulty": "beginner",
        "estimated_hours": 12,
        "milestones": [
            "Write structured PRD with user flows and edge-case matrix",
            "Compute CAC, LTV, and payback sensitivity scenarios in SQL/Excel",
            "Present executive dashboard & launch KPI scorecard",
        ],
        "resources": [{"title": "SQLBolt Interactive Guide", "url": "https://sqlbolt.com/"}],
    },
]

CURATED_INTERVIEW_QUESTIONS: list[dict[str, Any]] = [
    # Technical career-specific
    {
        "career_slug": "data-analyst",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "Explain the difference between WHERE and HAVING in SQL, and give an example "
            "where both appear in the same query."
        ),
        "guidance_points": ["WHERE", "HAVING", "GROUP BY", "aggregate", "filter"],
    },
    {
        "career_slug": "data-analyst",
        "category": "technical",
        "difficulty": "intermediate",
        "question_text": (
            "How would you investigate a sudden 18% drop in daily active users reported on a "
            "dashboard? Walk through data quality checks before business hypotheses."
        ),
        "guidance_points": ["logging", "pipeline", "segment", "platform", "cohort"],
    },
    {
        "career_slug": "backend-developer",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "Why should password hashes use Argon2id or bcrypt instead of SHA-256, and how do "
            "you protect refresh tokens on the web?"
        ),
        "guidance_points": ["salt", "work factor", "Argon2", "HttpOnly", "rotation"],
    },
    {
        "career_slug": "backend-developer",
        "category": "technical",
        "difficulty": "intermediate",
        "question_text": (
            "Explain N+1 query problems in SQLAlchemy ORMs and how you detect and resolve them."
        ),
        "guidance_points": ["eager", "joinedload", "selectinload", "index", "latency"],
    },
    {
        "career_slug": "python-developer",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "When would you use a Python generator instead of building a full list in memory?"
        ),
        "guidance_points": ["yield", "lazy", "memory", "iterator", "stream"],
    },
    {
        "career_slug": "frontend-developer",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "What makes an interactive modal accessible for keyboard and screen-reader users?"
        ),
        "guidance_points": ["Escape", "focus", "aria", "dialog", "contrast"],
    },
    {
        "career_slug": "frontend-developer",
        "category": "technical",
        "difficulty": "intermediate",
        "question_text": (
            "How do you handle optimistic UI updates safely when the backend mutation fails?"
        ),
        "guidance_points": ["rollback", "cache", "invalidate", "error", "previous"],
    },
    {
        "career_slug": "software-developer",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "Explain idempotency in HTTP APIs and why POST payments or bookings need safeguards."
        ),
        "guidance_points": ["PUT", "DELETE", "idempotency key", "retry", "transaction"],
    },
    {
        "career_slug": "data-scientist",
        "category": "technical",
        "difficulty": "intermediate",
        "question_text": (
            "How does data leakage happen during scaling or imputation before cross-validation, "
            "and how do Scikit-learn Pipelines prevent it?"
        ),
        "guidance_points": ["fit", "transform", "Pipeline", "validation", "fold"],
    },
    {
        "career_slug": "ai-ml-engineer",
        "category": "technical",
        "difficulty": "intermediate",
        "question_text": (
            "How do you evaluate a Retrieval-Augmented Generation (RAG) system separately for "
            "retrieval quality vs grounded answer accuracy?"
        ),
        "guidance_points": ["Recall", "precision", "hallucination", "citation", "chunk"],
    },
    {
        "career_slug": "cloud-engineer",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "What is least privilege in Cloud IAM, and why keep storage buckets private?"
        ),
        "guidance_points": ["IAM", "role", "presigned", "public", "policy"],
    },
    {
        "career_slug": "devops-engineer",
        "category": "technical",
        "difficulty": "intermediate",
        "question_text": (
            "Compare readiness probes vs liveness probes in Kubernetes or container orchestration."
        ),
        "guidance_points": ["traffic", "restart", "health", "startup", "rolling"],
    },
    {
        "career_slug": "cybersecurity-analyst",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "What is Broken Object Level Authorization (IDOR), and how should an API test for it?"
        ),
        "guidance_points": ["user_id", "ownership", "403", "authorization", "token"],
    },
    {
        "career_slug": "network-engineer",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "Walk through what happens across DNS, TCP, and TLS when a user opens an HTTPS site."
        ),
        "guidance_points": ["DNS", "SYN", "handshake", "certificate", "HTTP"],
    },
    {
        "career_slug": "business-analyst",
        "category": "technical",
        "difficulty": "beginner",
        "question_text": (
            "How do you translate an ambiguous stakeholder request into measurable KPIs and "
            "acceptance criteria?"
        ),
        "guidance_points": ["metric", "baseline", "edge case", "scope", "stakeholder"],
    },
    # Cross-career HR & Behavioral (career_slug=None)
    {
        "career_slug": None,
        "category": "hr",
        "difficulty": "beginner",
        "question_text": (
            "Tell me about yourself and why you are interested in this role or career track."
        ),
        "guidance_points": ["background", "project", "skill", "motivation", "impact"],
    },
    {
        "career_slug": None,
        "category": "hr",
        "difficulty": "beginner",
        "question_text": (
            "What is one skill gap you recently identified, and what concrete steps did you take "
            "to close it?"
        ),
        "guidance_points": ["gap", "practice", "project", "progress", "outcome"],
    },
    {
        "career_slug": None,
        "category": "behavioral",
        "difficulty": "beginner",
        "question_text": (
            "Describe a challenging bug or project blocker you debugged (use Situation, Task, "
            "Action, Result)."
        ),
        "guidance_points": ["Situation", "Action", "Result", "root cause", "learned"],
    },
    {
        "career_slug": None,
        "category": "behavioral",
        "difficulty": "intermediate",
        "question_text": (
            "Tell me about a time you disagreed with a teammate on a technical or design decision. "
            "How did you resolve it?"
        ),
        "guidance_points": ["listen", "tradeoff", "data", "compromise", "team"],
    },
    {
        "career_slug": None,
        "category": "behavioral",
        "difficulty": "intermediate",
        "question_text": (
            "How do you prioritize competing coursework, project deadlines, and interview prep "
            "when time is tight?"
        ),
        "guidance_points": ["prioritize", "deadline", "communicate", "scope", "schedule"],
    },
]


def ensure_default_prep_banks(db: Session) -> None:
    """Concurrency-safe idempotent seeding of curated projects and interview questions."""
    ensure_default_careers(db)
    existing_projects = db.scalar(select(ProjectCatalog.id).limit(1))
    existing_questions = db.scalar(select(InterviewQuestion.id).limit(1))
    if existing_projects is not None and existing_questions is not None:
        return

    with _PREP_SEED_LOCK:
        career_by_slug = {c.slug: c for c in db.scalars(select(Career)).all()}
        existing_slugs = set(db.scalars(select(ProjectCatalog.slug)).all())
        inserted = False

        for proj in CURATED_PROJECTS:
            if proj["slug"] in existing_slugs:
                continue
            career = career_by_slug.get(proj["career_slug"])
            if career is None:
                continue
            db.add(
                ProjectCatalog(
                    career_id=career.id,
                    slug=proj["slug"],
                    title=proj["title"],
                    problem_statement=proj["problem_statement"],
                    description=proj["description"],
                    technologies=proj["technologies"],
                    difficulty=proj["difficulty"],
                    estimated_hours=proj["estimated_hours"],
                    milestones=proj["milestones"],
                    resources=proj["resources"],
                    is_active=True,
                )
            )
            inserted = True

        existing_q_texts = set(db.scalars(select(InterviewQuestion.question_text)).all())
        for q in CURATED_INTERVIEW_QUESTIONS:
            if q["question_text"] in existing_q_texts:
                continue
            career = career_by_slug.get(q["career_slug"]) if q["career_slug"] else None
            db.add(
                InterviewQuestion(
                    career_id=career.id if career else None,
                    category=q["category"],
                    difficulty=q["difficulty"],
                    question_text=q["question_text"],
                    guidance_points=q["guidance_points"],
                    is_active=True,
                )
            )
            inserted = True

        if inserted:
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
