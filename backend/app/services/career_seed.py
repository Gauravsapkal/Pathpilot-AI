import re
import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.career import Career, CareerSkill
from app.models.profile import Skill

CAREER_DATASET_VERSION = "v1.0"
_SEED_LOCK = threading.Lock()


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


CAREER_CATALOGUE_DATA: list[dict[str, Any]] = [
    {
        "slug": "software-developer",
        "title": "Software Developer",
        "category": "software",
        "description": (
            "Design, build, test, and maintain reliable software applications, "
            "APIs, and user-facing systems across the development lifecycle."
        ),
        "responsibilities": [
            "Write clean, modular, and testable application code.",
            "Collaborate with product and QA peers to debug and ship features.",
            "Design relational data models and integrate RESTful APIs.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-2 years (Internships & portfolio projects valued)",
        "interest_vector": {
            "programming": 0.95,
            "technical_building": 0.90,
            "problem_solving": 0.85,
            "design_ux": 0.40,
            "cloud_infra": 0.45,
        },
        "related_career_slugs": ["backend-developer", "python-developer", "frontend-developer"],
        "required_skills": [
            ("Python", "intermediate", 1.0),
            ("Git", "intermediate", 0.9),
            ("SQL", "beginner", 0.8),
            ("REST APIs", "beginner", 0.9),
        ],
        "preferred_skills": [
            ("TypeScript", "beginner", 0.6),
            ("Docker", "beginner", 0.5),
            ("Automated Testing", "beginner", 0.6),
        ],
        "learning_resources": [
            {"title": "CS50x Introduction to Computer Science", "url": "https://cs50.harvard.edu/x/"},
            {"title": "Git & GitHub Official Documentation", "url": "https://docs.github.com/"},
        ],
        "project_ideas": [
            "Student Expense & Budget API with PostgreSQL and Unit Tests",
            "CLI Task Automation & Scheduling Utility",
        ],
    },
    {
        "slug": "python-developer",
        "title": "Python Developer",
        "category": "software",
        "description": (
            "Build backend services, automation scripts, data pipelines, and web APIs "
            "using Python ecosystems such as FastAPI, Django, and Pandas."
        ),
        "responsibilities": [
            "Develop backend REST APIs and background job workers in Python.",
            "Write automated Pytest test suites and optimize database queries.",
            "Automate data ingestion, reporting, and integration workflows.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-1 years",
        "interest_vector": {
            "programming": 0.95,
            "technical_building": 0.85,
            "problem_solving": 0.85,
            "data_analytics": 0.55,
            "ai_ml": 0.45,
        },
        "related_career_slugs": ["backend-developer", "software-developer", "data-analyst"],
        "required_skills": [
            ("Python", "intermediate", 1.0),
            ("FastAPI", "beginner", 0.9),
            ("PostgreSQL", "beginner", 0.85),
            ("Git", "beginner", 0.8),
        ],
        "preferred_skills": [
            ("Docker", "beginner", 0.55),
            ("Pytest", "beginner", 0.65),
            ("Redis", "beginner", 0.5),
        ],
        "learning_resources": [
            {"title": "Official Python Tutorial", "url": "https://docs.python.org/3/tutorial/"},
            {"title": "FastAPI Official Guide", "url": "https://fastapi.tiangolo.com/"},
        ],
        "project_ideas": [
            "FastAPI Bookmark & Knowledge Base Service with Alembic",
            "Automated CSV-to-PostgreSQL Ingestion CLI",
        ],
    },
    {
        "slug": "frontend-developer",
        "title": "Frontend Developer",
        "category": "software",
        "description": (
            "Build responsive, accessible, and fast web user interfaces using React, "
            "TypeScript, Tailwind CSS, and modern browser APIs."
        ),
        "responsibilities": [
            "Translate product wireframes into accessible React and TypeScript components.",
            "Integrate REST APIs cleanly with loading, empty, and error states.",
            "Ensure cross-browser and mobile responsiveness with automated E2E tests.",
        ],
        "min_education_level": "class_12",
        "experience_expectation": "Internship / Fresher / 0-1 years",
        "interest_vector": {
            "design_ux": 0.95,
            "programming": 0.80,
            "technical_building": 0.75,
            "problem_solving": 0.65,
        },
        "related_career_slugs": ["software-developer", "backend-developer"],
        "required_skills": [
            ("React", "intermediate", 1.0),
            ("TypeScript", "intermediate", 0.95),
            ("HTML/CSS", "intermediate", 0.9),
            ("Tailwind CSS", "beginner", 0.8),
        ],
        "preferred_skills": [
            ("Accessibility", "beginner", 0.6),
            ("Git", "beginner", 0.5),
            ("Playwright", "beginner", 0.5),
        ],
        "learning_resources": [
            {"title": "React Official Docs", "url": "https://react.dev/learn"},
            {"title": "MDN Web Docs: Accessibility", "url": "https://developer.mozilla.org/en-US/docs/Web/Accessibility"},
        ],
        "project_ideas": [
            "Accessible Student Study Planner with Keyboard Navigation",
            "Interactive Job Tracker UI with Filtering and Local Persistence",
        ],
    },
    {
        "slug": "backend-developer",
        "title": "Backend Developer",
        "category": "software",
        "description": (
            "Architect scalable APIs, relational databases, authentication workflows, "
            "caching layers, and background processing pipelines."
        ),
        "responsibilities": [
            "Design secure API contracts, RBAC authorization, and database schemas.",
            "Optimize SQL queries, indexing, and Redis caching strategies.",
            "Build resilient background tasks and third-party API integrations.",
        ],
        "min_education_level": "undergraduate",
        "experience_expectation": "Fresher / 0-2 years",
        "interest_vector": {
            "programming": 0.95,
            "technical_building": 0.90,
            "problem_solving": 0.85,
            "cloud_infra": 0.65,
        },
        "related_career_slugs": ["python-developer", "software-developer", "cloud-engineer"],
        "required_skills": [
            ("Python", "intermediate", 1.0),
            ("PostgreSQL", "intermediate", 0.95),
            ("REST APIs", "intermediate", 0.95),
            ("SQL", "intermediate", 0.9),
        ],
        "preferred_skills": [
            ("Redis", "beginner", 0.6),
            ("Docker", "beginner", 0.6),
            ("FastAPI", "beginner", 0.6),
        ],
        "learning_resources": [
            {"title": "PostgreSQL Tutorial", "url": "https://www.postgresql.org/docs/current/tutorial.html"},
            {"title": "OWASP API Security Top 10", "url": "https://owasp.org/API-Security/"},
        ],
        "project_ideas": [
            "Multi-Tenant URL Shortener with Redis Rate Limiting",
            "Role-Based Ticketing REST API with Pytest Coverage",
        ],
    },
    {
        "slug": "data-analyst",
        "title": "Data Analyst",
        "category": "data_ai",
        "description": (
            "Clean, query, and visualize structured data to uncover trends, track KPIs, "
            "and help organizations make evidence-based decisions."
        ),
        "responsibilities": [
            "Write SQL queries and Python/Pandas scripts to clean and aggregate datasets.",
            "Build interactive KPI dashboards in Power BI or visualization libraries.",
            "Present clear analytical summaries and statistical comparisons.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-1 years",
        "interest_vector": {
            "data_analytics": 0.98,
            "problem_solving": 0.85,
            "ai_ml": 0.45,
            "programming": 0.55,
        },
        "related_career_slugs": ["business-analyst", "data-scientist", "python-developer"],
        "required_skills": [
            ("SQL", "intermediate", 1.0),
            ("Excel", "intermediate", 0.9),
            ("Python", "beginner", 0.85),
            ("Pandas", "beginner", 0.9),
            ("Data Visualization", "beginner", 0.85),
        ],
        "preferred_skills": [
            ("Power BI", "beginner", 0.65),
            ("Statistics", "beginner", 0.65),
        ],
        "learning_resources": [
            {"title": "Pandas User Guide", "url": "https://pandas.pydata.org/docs/user_guide/index.html"},
            {"title": "Mode SQL Tutorial", "url": "https://mode.com/sql-tutorial/"},
        ],
        "project_ideas": [
            "E-Commerce Cohort & Churn Analysis in SQL and Pandas",
            "Public Transit Ridership KPI Dashboard",
        ],
    },
    {
        "slug": "data-scientist",
        "title": "Data Scientist",
        "category": "data_ai",
        "description": (
            "Apply statistical modeling, feature engineering, and machine learning "
            "experiments to extract predictive insights from complex datasets."
        ),
        "responsibilities": [
            "Conduct exploratory data analysis, hypothesis testing, and feature engineering.",
            "Train and validate supervised/unsupervised Scikit-learn models.",
            "Communicate model limitations, evaluation metrics, and business trade-offs.",
        ],
        "min_education_level": "undergraduate",
        "experience_expectation": "Fresher / Graduate / 0-2 years",
        "interest_vector": {
            "data_analytics": 0.95,
            "ai_ml": 0.95,
            "problem_solving": 0.90,
            "programming": 0.75,
        },
        "related_career_slugs": ["ai-ml-engineer", "data-analyst", "business-analyst"],
        "required_skills": [
            ("Python", "intermediate", 1.0),
            ("Pandas", "intermediate", 0.95),
            ("Scikit-learn", "intermediate", 0.95),
            ("Statistics", "intermediate", 0.9),
            ("SQL", "intermediate", 0.85),
        ],
        "preferred_skills": [
            ("NumPy", "intermediate", 0.65),
            ("Data Visualization", "beginner", 0.6),
        ],
        "learning_resources": [
            {"title": "Scikit-learn User Guide", "url": "https://scikit-learn.org/stable/user_guide.html"},
            {"title": "StatQuest Foundations", "url": "https://statquest.org/"},
        ],
        "project_ideas": [
            "Student Dropout Risk Prediction with Cross-Validated Pipelines",
            "Customer Segmentation & Explainable Clustering Report",
        ],
    },
    {
        "slug": "ai-ml-engineer",
        "title": "AI / ML Engineer",
        "category": "data_ai",
        "description": (
            "Engineer production machine learning pipelines, NLP workflows, and "
            "AI-backed inference services with rigorous evaluation and guardrails."
        ),
        "responsibilities": [
            "Build reproducible training, validation, and evaluation pipelines.",
            "Expose ML and NLP capabilities behind low-latency FastAPI endpoints.",
            "Monitor data quality, model performance, and ethical AI guardrails.",
        ],
        "min_education_level": "undergraduate",
        "experience_expectation": "Fresher / Graduate / 0-2 years",
        "interest_vector": {
            "ai_ml": 0.98,
            "programming": 0.85,
            "data_analytics": 0.80,
            "technical_building": 0.80,
            "problem_solving": 0.90,
        },
        "related_career_slugs": ["data-scientist", "python-developer", "backend-developer"],
        "required_skills": [
            ("Python", "advanced", 1.0),
            ("Scikit-learn", "intermediate", 0.95),
            ("Pandas", "intermediate", 0.9),
            ("NumPy", "intermediate", 0.85),
            ("FastAPI", "beginner", 0.8),
        ],
        "preferred_skills": [
            ("NLP", "beginner", 0.65),
            ("Docker", "beginner", 0.6),
            ("Git", "intermediate", 0.55),
        ],
        "learning_resources": [
            {"title": "Google Machine Learning Crash Course", "url": "https://developers.google.com/machine-learning/crash-course"},
            {"title": "Scikit-learn Model Evaluation Docs", "url": "https://scikit-learn.org/stable/modules/model_evaluation.html"},
        ],
        "project_ideas": [
            "Resume Skill Extractor & Job Relevance Scorer API",
            "Offline Cross-Validated Career Classification Benchmark",
        ],
    },
    {
        "slug": "cybersecurity-analyst",
        "title": "Cybersecurity Analyst",
        "category": "security_cloud",
        "description": (
            "Protect applications, networks, and cloud assets through security monitoring, "
            "vulnerability assessment, access control hardening, and incident triage."
        ),
        "responsibilities": [
            "Investigate authentication anomalies, firewall logs, and security alerts.",
            "Assess web and API vulnerabilities against OWASP Top 10 standards.",
            "Document remediation steps and enforce least-privilege controls.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-2 years",
        "interest_vector": {
            "cybersecurity": 0.98,
            "problem_solving": 0.85,
            "cloud_infra": 0.65,
            "technical_building": 0.60,
        },
        "related_career_slugs": ["network-engineer", "cloud-engineer", "devops-engineer"],
        "required_skills": [
            ("Networking", "intermediate", 1.0),
            ("Linux", "intermediate", 0.95),
            ("OWASP Top 10", "beginner", 0.9),
            ("Log Analysis", "beginner", 0.85),
        ],
        "preferred_skills": [
            ("Python", "beginner", 0.6),
            ("Cloud Security", "beginner", 0.6),
        ],
        "learning_resources": [
            {"title": "OWASP Top 10 Official Guide", "url": "https://owasp.org/www-project-top-ten/"},
            {"title": "PortSwigger Web Security Academy", "url": "https://portswigger.net/web-security"},
        ],
        "project_ideas": [
            "Auth Log Anomaly Detector in Python",
            "OWASP Security Checklist Audit for a Sample Web API",
        ],
    },
    {
        "slug": "cloud-engineer",
        "title": "Cloud Engineer",
        "category": "security_cloud",
        "description": (
            "Design, provision, and maintain resilient cloud environments, managed "
            "databases, container runtimes, and secure networking topologies."
        ),
        "responsibilities": [
            "Configure containerized services, managed PostgreSQL, and Redis instances.",
            "Implement IAM least privilege, TLS, backups, and health monitoring.",
            "Automate repeatable infrastructure using Infrastructure-as-Code tools.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-2 years",
        "interest_vector": {
            "cloud_infra": 0.98,
            "technical_building": 0.85,
            "cybersecurity": 0.60,
            "problem_solving": 0.75,
        },
        "related_career_slugs": ["devops-engineer", "backend-developer", "network-engineer"],
        "required_skills": [
            ("Linux", "intermediate", 1.0),
            ("Docker", "intermediate", 0.95),
            ("Networking", "beginner", 0.85),
            ("PostgreSQL", "beginner", 0.8),
        ],
        "preferred_skills": [
            ("Terraform", "beginner", 0.65),
            ("CI/CD", "beginner", 0.6),
            ("Python", "beginner", 0.5),
        ],
        "learning_resources": [
            {"title": "Docker Official Get Started", "url": "https://docs.docker.com/get-started/"},
            {"title": "Linux Journey", "url": "https://linuxjourney.com/"},
        ],
        "project_ideas": [
            "Multi-Container Web Stack with Automated Backup Script",
            "Zero-Downtime Health-Checked Deployment Blueprint",
        ],
    },
    {
        "slug": "devops-engineer",
        "title": "DevOps Engineer",
        "category": "security_cloud",
        "description": (
            "Bridge software development and operations through automated CI/CD pipelines, "
            "container orchestration, observability, and reliable release engineering."
        ),
        "responsibilities": [
            "Build automated lint, test, and container deployment CI/CD workflows.",
            "Manage Docker environments, secrets, and rolling database migrations.",
            "Instrument structured logs, health checks, and latency alerts.",
        ],
        "min_education_level": "undergraduate",
        "experience_expectation": "Fresher / 0-2 years",
        "interest_vector": {
            "cloud_infra": 0.95,
            "technical_building": 0.90,
            "programming": 0.70,
            "problem_solving": 0.80,
        },
        "related_career_slugs": ["cloud-engineer", "backend-developer", "cybersecurity-analyst"],
        "required_skills": [
            ("Docker", "intermediate", 1.0),
            ("Linux", "intermediate", 0.95),
            ("CI/CD", "intermediate", 0.9),
            ("Git", "intermediate", 0.9),
        ],
        "preferred_skills": [
            ("Python", "beginner", 0.6),
            ("Terraform", "beginner", 0.6),
            ("Redis", "beginner", 0.5),
        ],
        "learning_resources": [
            {"title": "GitHub Actions Documentation", "url": "https://docs.github.com/en/actions"},
            {"title": "The Twelve-Factor App", "url": "https://12factor.net/"},
        ],
        "project_ideas": [
            "Full-Stack CI/CD Pipeline with Automated Playwright & Pytest Gates",
            "Containerized Observability Stack with Health Probes",
        ],
    },
    {
        "slug": "network-engineer",
        "title": "Network Engineer",
        "category": "security_cloud",
        "description": (
            "Plan, configure, and troubleshoot enterprise IP networks, routing, DNS, "
            "firewalls, and VPN connectivity for reliable communication."
        ),
        "responsibilities": [
            "Configure TCP/IP subnets, VLANs, DNS, and firewall security policies.",
            "Diagnose packet loss, latency bottlenecks, and routing failures.",
            "Maintain network diagrams, uptime SLAs, and hardware redundancy.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-2 years",
        "interest_vector": {
            "cloud_infra": 0.85,
            "cybersecurity": 0.75,
            "technical_building": 0.75,
            "problem_solving": 0.80,
        },
        "related_career_slugs": ["cybersecurity-analyst", "cloud-engineer"],
        "required_skills": [
            ("Networking", "advanced", 1.0),
            ("Linux", "intermediate", 0.9),
            ("Log Analysis", "beginner", 0.8),
        ],
        "preferred_skills": [
            ("Cloud Security", "beginner", 0.6),
            ("Python", "beginner", 0.5),
        ],
        "learning_resources": [
            {"title": "Cloudflare Learning Center: Networking", "url": "https://www.cloudflare.com/learning/"},
            {"title": "Wireshark User Guide", "url": "https://www.wireshark.org/docs/"},
        ],
        "project_ideas": [
            "Home Lab Subnetting & Firewall Rule Simulation",
            "Automated Ping/DNS Latency Monitor in Python",
        ],
    },
    {
        "slug": "business-analyst",
        "title": "Business Analyst",
        "category": "data_ai",
        "description": (
            "Translate business questions into structured requirements, SQL analyses, "
            "process workflows, and executive dashboards across product and operations teams."
        ),
        "responsibilities": [
            "Elicit stakeholder requirements and write clear user stories and acceptance criteria.",
            "Analyze operational KPIs using Excel, SQL, and BI dashboards.",
            "Identify process bottlenecks and quantify improvement impact.",
        ],
        "min_education_level": "diploma",
        "experience_expectation": "Fresher / 0-2 years",
        "interest_vector": {
            "data_analytics": 0.85,
            "problem_solving": 0.85,
            "design_ux": 0.45,
        },
        "related_career_slugs": ["data-analyst", "data-scientist"],
        "required_skills": [
            ("Excel", "intermediate", 1.0),
            ("SQL", "beginner", 0.9),
            ("Data Visualization", "beginner", 0.85),
            ("Power BI", "beginner", 0.8),
        ],
        "preferred_skills": [
            ("Statistics", "beginner", 0.6),
            ("Python", "beginner", 0.5),
        ],
        "learning_resources": [
            {"title": "Microsoft Power BI Learning", "url": "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"},
            {"title": "SQLBolt Interactive Lessons", "url": "https://sqlbolt.com/"},
        ],
        "project_ideas": [
            "Campus Placement Funnel Requirements & KPI Dashboard",
            "Retail Inventory Optimization Case Study",
        ],
    },
]


def ensure_default_careers(db: Session) -> None:
    """Idempotently and concurrency-safely seed the 12-career catalogue."""
    with _SEED_LOCK:
        existing_slugs = set(db.scalars(select(Career.slug)).all())
        if len(existing_slugs) >= len(CAREER_CATALOGUE_DATA):
            return

        skill_cache: dict[str, Skill] = {
            s.slug: s for s in db.scalars(select(Skill)).all()
        }

        def get_or_create_skill(name: str) -> Skill:
            slug = _slugify(name)
            if slug in skill_cache:
                return skill_cache[slug]
            skill = Skill(slug=slug, name=name, category="technical", aliases=[])
            db.add(skill)
            db.flush()
            skill_cache[slug] = skill
            return skill

        added = False
        for entry in CAREER_CATALOGUE_DATA:
            if entry["slug"] in existing_slugs:
                continue

            career = Career(
                slug=entry["slug"],
                title=entry["title"],
                category=entry["category"],
                description=entry["description"],
                responsibilities=entry["responsibilities"],
                min_education_level=entry["min_education_level"],
                experience_expectation=entry["experience_expectation"],
                interest_vector=entry["interest_vector"],
                related_career_slugs=entry["related_career_slugs"],
                learning_resources=entry["learning_resources"],
                project_ideas=entry["project_ideas"],
                dataset_version=CAREER_DATASET_VERSION,
                is_active=True,
            )
            db.add(career)
            db.flush()

            for skill_name, target_prof, weight in entry["required_skills"]:
                sk = get_or_create_skill(skill_name)
                db.add(
                    CareerSkill(
                        career_id=career.id,
                        skill_id=sk.id,
                        requirement_type="required",
                        target_proficiency=target_prof,
                        weight=weight,
                    )
                )
            for skill_name, target_prof, weight in entry["preferred_skills"]:
                sk = get_or_create_skill(skill_name)
                db.add(
                    CareerSkill(
                        career_id=career.id,
                        skill_id=sk.id,
                        requirement_type="preferred",
                        target_proficiency=target_prof,
                        weight=weight,
                    )
                )
            added = True

        if added:
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
