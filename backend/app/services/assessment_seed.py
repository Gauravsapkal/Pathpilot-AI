import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.assessment import AssessmentOption, AssessmentQuestion

_ASSESSMENT_SEED_LOCK = threading.Lock()

DEFAULT_ASSESSMENT_QUESTIONS: list[dict[str, Any]] = [
    {
        "code": "q01_problem_solving",
        "category": "Problem Solving",
        "prompt": "When faced with a complex problem, which approach excites you most?",
        "question_type": "single_choice",
        "domain_weights": {},
        "display_order": 1,
        "options": [
            {
                "label": "Writing clean code and designing modular software logic",
                "value": "software_logic",
                "score_vector": {
                    "programming": 3.0,
                    "problem_solving": 2.5,
                    "technical_building": 2.5,
                },
            },
            {
                "label": "Exploring spreadsheets, SQL queries, and patterns in datasets",
                "value": "data_patterns",
                "score_vector": {"data_analytics": 3.0, "problem_solving": 2.5, "ai_ml": 1.5},
            },
            {
                "label": "Sketching intuitive user flows, layouts, and visual prototypes",
                "value": "visual_ux",
                "score_vector": {"design_ux": 3.0, "technical_building": 1.5, "programming": 1.0},
            },
            {
                "label": "Auditing systems for vulnerabilities, risks, or failure points",
                "value": "security_audit",
                "score_vector": {"cybersecurity": 3.0, "cloud_infra": 2.0, "problem_solving": 2.0},
            },
        ],
    },
    {
        "code": "q02_technical_interests",
        "category": "Technical Interests",
        "prompt": "Which technology areas would you enjoy working on every week? (Select up to 3)",
        "question_type": "multi_select",
        "max_selections": 3,
        "domain_weights": {},
        "display_order": 2,
        "options": [
            {
                "label": "Web & API software development",
                "value": "web_apis",
                "score_vector": {"programming": 2.5, "technical_building": 2.5},
            },
            {
                "label": "Data analytics, dashboards & business metrics",
                "value": "analytics_bi",
                "score_vector": {"data_analytics": 3.0},
            },
            {
                "label": "Artificial intelligence, machine learning & NLP",
                "value": "ai_ml",
                "score_vector": {"ai_ml": 3.0, "data_analytics": 1.5, "programming": 1.5},
            },
            {
                "label": "UI/UX interfaces & frontend interactions",
                "value": "ui_ux",
                "score_vector": {"design_ux": 3.0, "programming": 1.0},
            },
            {
                "label": "Cybersecurity, ethical hacking & network defense",
                "value": "security",
                "score_vector": {"cybersecurity": 3.0},
            },
            {
                "label": "Cloud platforms, Linux, Docker & DevOps automation",
                "value": "cloud_devops",
                "score_vector": {"cloud_infra": 3.0, "technical_building": 1.5},
            },
        ],
    },
    {
        "code": "q03_programming_enjoyment",
        "category": "Programming",
        "prompt": "How much do you enjoy writing, debugging, and refactoring code?",
        "question_type": "rating_scale",
        "min_rating": 1,
        "max_rating": 5,
        "domain_weights": {"programming": 3.0, "technical_building": 2.0, "problem_solving": 1.5},
        "display_order": 3,
        "options": [],
    },
    {
        "code": "q04_data_analytics_enjoyment",
        "category": "Data & Analytics",
        "prompt": (
            "How interested are you in analyzing numbers, statistics, "
            "and trends to guide decisions?"
        ),
        "question_type": "rating_scale",
        "min_rating": 1,
        "max_rating": 5,
        "domain_weights": {"data_analytics": 3.0, "problem_solving": 1.5},
        "display_order": 4,
        "options": [],
    },
    {
        "code": "q05_ai_ml_enjoyment",
        "category": "AI & Machine Learning",
        "prompt": (
            "How excited are you to train predictive models, evaluate algorithms, "
            "and build AI systems?"
        ),
        "question_type": "rating_scale",
        "min_rating": 1,
        "max_rating": 5,
        "domain_weights": {"ai_ml": 3.0, "data_analytics": 1.5, "programming": 1.0},
        "display_order": 5,
        "options": [],
    },
    {
        "code": "q06_design_enjoyment",
        "category": "Design & Frontend",
        "prompt": (
            "How much do you enjoy crafting clean visual layouts, typography, "
            "and user-friendly interfaces?"
        ),
        "question_type": "rating_scale",
        "min_rating": 1,
        "max_rating": 5,
        "domain_weights": {"design_ux": 3.0, "technical_building": 1.0},
        "display_order": 6,
        "options": [],
    },
    {
        "code": "q07_cybersecurity_enjoyment",
        "category": "Cybersecurity",
        "prompt": (
            "How interested are you in investigating security threats, network traffic, "
            "and access controls?"
        ),
        "question_type": "rating_scale",
        "min_rating": 1,
        "max_rating": 5,
        "domain_weights": {"cybersecurity": 3.0, "problem_solving": 1.0},
        "display_order": 7,
        "options": [],
    },
    {
        "code": "q08_cloud_infra_enjoyment",
        "category": "Cloud & Infrastructure",
        "prompt": (
            "How much do you enjoy automating servers, containers, CI/CD pipelines, "
            "and cloud infrastructure?"
        ),
        "question_type": "rating_scale",
        "min_rating": 1,
        "max_rating": 5,
        "domain_weights": {"cloud_infra": 3.0, "technical_building": 1.5},
        "display_order": 8,
        "options": [],
    },
    {
        "code": "q09_learning_preference",
        "category": "Learning Style",
        "prompt": "How do you learn technical skills most effectively?",
        "question_type": "single_choice",
        "domain_weights": {},
        "display_order": 9,
        "options": [
            {
                "label": "Building hands-on mini-projects step by step",
                "value": "hands_on_projects",
                "score_vector": {"technical_building": 1.5, "programming": 1.0},
            },
            {
                "label": "Structured courses, documentation, and guided exercises",
                "value": "structured_courses",
                "score_vector": {"problem_solving": 1.0, "data_analytics": 0.5},
            },
            {
                "label": "Solving coding challenges, labs, and real-world case studies",
                "value": "labs_and_challenges",
                "score_vector": {"problem_solving": 1.5, "cybersecurity": 0.5, "ai_ml": 0.5},
            },
        ],
    },
    {
        "code": "q10_career_goal",
        "category": "Career Goals",
        "prompt": "What is your primary 6–12 month career objective?",
        "question_type": "single_choice",
        "domain_weights": {},
        "display_order": 10,
        "options": [
            {
                "label": "Land my first internship or fresher software/web role",
                "value": "fresher_software_role",
                "score_vector": {"programming": 1.0, "technical_building": 1.0},
            },
            {
                "label": "Transition into a Data Analytics or AI/ML role with portfolio projects",
                "value": "data_ai_role",
                "score_vector": {"data_analytics": 1.0, "ai_ml": 1.0},
            },
            {
                "label": "Build strong Cloud, DevOps, or Cybersecurity readiness",
                "value": "cloud_security_role",
                "score_vector": {"cloud_infra": 1.0, "cybersecurity": 1.0},
            },
            {
                "label": "Explore multiple tech paths before specializing",
                "value": "explore_paths",
                "score_vector": {"problem_solving": 1.0},
            },
        ],
    },
]


def ensure_default_assessment_questions(db: Session) -> None:
    """Idempotently and concurrency-safely seed default assessment questions."""
    with _ASSESSMENT_SEED_LOCK:
        existing_codes = set(db.scalars(select(AssessmentQuestion.code)).all())
        added = False
        for q_data in DEFAULT_ASSESSMENT_QUESTIONS:
            if q_data["code"] in existing_codes:
                continue
            question = AssessmentQuestion(
                code=q_data["code"],
                category=q_data["category"],
                prompt=q_data["prompt"],
                question_type=q_data["question_type"],
                is_required=True,
                min_rating=q_data.get("min_rating"),
                max_rating=q_data.get("max_rating"),
                max_selections=q_data.get("max_selections"),
                domain_weights=q_data.get("domain_weights", {}),
                display_order=q_data["display_order"],
                is_active=True,
            )
            for idx, opt in enumerate(q_data.get("options", []), start=1):
                question.options.append(
                    AssessmentOption(
                        label=opt["label"],
                        value=opt["value"],
                        score_vector=opt["score_vector"],
                        display_order=idx,
                    )
                )
            db.add(question)
            added = True

        if added:
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
