from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from app.models.career import Career
from app.models.profile import StudentProfile

ENGINE_TYPE = "deterministic_weighted_v1"
WEIGHTS_CONFIG: dict[str, float] = {
    "skills": 0.50,
    "interests": 0.30,
    "education": 0.20,
}

PROFICIENCY_SCORE: dict[str, float] = {
    "beginner": 0.45,
    "intermediate": 0.75,
    "advanced": 1.00,
}

EDUCATION_TIER: dict[str, int] = {
    "class_10": 1,
    "class_12": 2,
    "diploma": 3,
    "undergraduate": 4,
    "postgraduate": 5,
    "graduate_fresher": 5,
}

INTEREST_DOMAINS: tuple[str, ...] = (
    "programming",
    "data_analytics",
    "ai_ml",
    "design_ux",
    "cybersecurity",
    "cloud_infra",
    "problem_solving",
    "technical_building",
)

INTEREST_KEYWORDS: dict[str, tuple[str, ...]] = {
    "programming": ("software", "python", "backend", "coding", "api", "web", "developer"),
    "data_analytics": ("data", "analytics", "sql", "bi", "statistics", "excel", "dashboard"),
    "ai_ml": ("ai", "ml", "machine learning", "nlp", "deep learning", "data science"),
    "design_ux": ("design", "ui", "ux", "frontend", "react", "css", "interface"),
    "cybersecurity": ("security", "cyber", "owasp", "threat", "pentest", "network defense"),
    "cloud_infra": ("cloud", "devops", "docker", "linux", "kubernetes", "aws", "network"),
    "problem_solving": ("algorithm", "logic", "problem", "system"),
    "technical_building": ("build", "architecture", "automation", "engineering"),
}


@dataclass(frozen=True)
class CareerMatchResult:
    career: Career
    rank: int
    total_score: float
    skill_score: float
    interest_score: float
    education_score: float
    matched_skills: list[dict[str, Any]]
    missing_skills: list[dict[str, Any]]
    explanation: list[str]


def _build_student_interest_vector(
    assessment_domain_scores: dict[str, float] | None,
    profile_interests: list[str],
) -> tuple[np.ndarray, bool]:
    """Build normalized 8-D student interest vector from assessment + profile tags."""
    if assessment_domain_scores:
        vec = np.array(
            [float(assessment_domain_scores.get(d, 0.0)) for d in INTEREST_DOMAINS],
            dtype=np.float64,
        )
        if np.linalg.norm(vec) > 0:
            return vec / 100.0, True

    # Fallback when assessment is not yet submitted: infer deterministic signal from profile tags
    vec = np.zeros(len(INTEREST_DOMAINS), dtype=np.float64)
    lowered_tags = [tag.strip().lower() for tag in profile_interests if tag.strip()]
    if lowered_tags:
        for idx, domain in enumerate(INTEREST_DOMAINS):
            keywords = INTEREST_KEYWORDS[domain]
            hits = sum(1 for tag in lowered_tags if any(kw in tag for kw in keywords))
            if hits > 0:
                vec[idx] = min(1.0, 0.5 + 0.25 * hits)
    return vec, False


def _compute_education_score(
    student_level: str | None,
    min_required_level: str,
    branch: str | None,
    career_category: str,
) -> tuple[float, str]:
    s_tier = EDUCATION_TIER.get(student_level or "", 3)
    req_tier = EDUCATION_TIER.get(min_required_level, 4)

    if s_tier >= req_tier:
        base = 95.0
        reason = (
            f"Education fit: '{student_level or 'unspecified'}' meets minimum "
            f"'{min_required_level}' expectation"
        )
    elif s_tier == req_tier - 1:
        base = 72.0
        reason = (
            f"Education fit: '{student_level}' is one step below typical "
            f"'{min_required_level}' entry level"
        )
    else:
        base = 45.0
        reason = (
            f"Education fit: '{student_level}' is early for typical "
            f"'{min_required_level}' entry expectations"
        )

    if branch:
        b = branch.lower()
        if any(k in b for k in ("computer", "cs", "it", "software", "data", "ai", "ece")):
            base = min(100.0, base + 5.0)
        elif career_category == "data_ai" and any(k in b for k in ("math", "stat", "commerce")):
            base = min(100.0, base + 5.0)

    return round(base, 1), reason


def generate_career_recommendations(
    careers: list[Career],
    profile: StudentProfile | None,
    assessment_domain_scores: dict[str, float] | None = None,
) -> list[CareerMatchResult]:
    """Rank careers deterministically using 50% skills, 30% interests, and 20% education."""
    if not careers:
        return []

    student_skill_map: dict[str, str] = {}
    if profile is not None:
        for link in profile.skills:
            if link.skill is not None:
                student_skill_map[link.skill.slug] = link.proficiency

    student_vec, used_assessment = _build_student_interest_vector(
        assessment_domain_scores=assessment_domain_scores,
        profile_interests=list(profile.interests or []) if profile else [],
    )
    has_interest_signal = float(np.linalg.norm(student_vec)) > 0.0

    career_interest_matrix = np.array(
        [
            [float((c.interest_vector or {}).get(d, 0.0)) for d in INTEREST_DOMAINS]
            for c in careers
        ],
        dtype=np.float64,
    )

    if has_interest_signal:
        similarities = cosine_similarity(
            student_vec.reshape(1, -1), career_interest_matrix
        ).flatten()
        interest_scores = np.clip(similarities * 100.0, 0.0, 100.0)
    else:
        interest_scores = np.full(len(careers), 50.0, dtype=np.float64)

    rows: list[dict[str, Any]] = []
    details_by_slug: dict[str, dict[str, Any]] = {}

    for idx, career in enumerate(careers):
        total_weight = 0.0
        earned_weight = 0.0
        matched: list[dict[str, Any]] = []
        missing: list[dict[str, Any]] = []

        sorted_career_skills = sorted(
            career.skills,
            key=lambda cs: (
                0 if cs.requirement_type == "required" else 1,
                -cs.weight,
                cs.skill.slug,
            ),
        )

        for cs in sorted_career_skills:
            if cs.skill is None:
                continue
            base_w = float(cs.weight) * (1.0 if cs.requirement_type == "required" else 0.5)
            total_weight += base_w
            target_level = PROFICIENCY_SCORE.get(cs.target_proficiency, 0.75)

            stu_prof = student_skill_map.get(cs.skill.slug)
            if stu_prof is not None:
                stu_level = PROFICIENCY_SCORE.get(stu_prof, 0.45)
                ratio = min(1.0, stu_level / max(0.1, target_level))
                earned_weight += base_w * ratio
                matched.append(
                    {
                        "slug": cs.skill.slug,
                        "name": cs.skill.name,
                        "student_proficiency": stu_prof,
                        "target_proficiency": cs.target_proficiency,
                        "requirement_type": cs.requirement_type,
                    }
                )
            else:
                missing.append(
                    {
                        "slug": cs.skill.slug,
                        "name": cs.skill.name,
                        "target_proficiency": cs.target_proficiency,
                        "requirement_type": cs.requirement_type,
                    }
                )

        skill_score = round((earned_weight / total_weight) * 100.0, 1) if total_weight > 0 else 0.0
        interest_score = round(float(interest_scores[idx]), 1)
        education_score, edu_reason = _compute_education_score(
            student_level=profile.education_level if profile else None,
            min_required_level=career.min_education_level,
            branch=profile.branch if profile else None,
            career_category=career.category,
        )

        total_score = round(
            WEIGHTS_CONFIG["skills"] * skill_score
            + WEIGHTS_CONFIG["interests"] * interest_score
            + WEIGHTS_CONFIG["education"] * education_score,
            1,
        )

        explanations: list[str] = []
        if matched:
            top_matched = ", ".join(m["name"] for m in matched[:3])
            explanations.append(
                f"Skill alignment ({skill_score}%): matched {top_matched}"
            )
        else:
            explanations.append(
                f"Skill alignment ({skill_score}%): add core skills to your profile to raise match"
            )

        if used_assessment:
            explanations.append(
                f"Interest alignment ({interest_score}%): computed via cosine similarity "
                "from your latest assessment"
            )
        elif has_interest_signal:
            explanations.append(
                f"Interest alignment ({interest_score}%): estimated from profile interest tags "
                "(take Career Assessment for higher precision)"
            )
        else:
            explanations.append(
                "Interest alignment (50.0% baseline): complete the Career Assessment to personalize"
            )

        explanations.append(edu_reason)

        rows.append(
            {
                "slug": career.slug,
                "total_score": total_score,
                "skill_score": skill_score,
                "interest_score": interest_score,
                "education_score": education_score,
            }
        )
        details_by_slug[career.slug] = {
            "career": career,
            "matched": matched,
            "missing": missing,
            "explanation": explanations,
        }

    df = pd.DataFrame(rows).sort_values(
        by=["total_score", "skill_score", "interest_score", "slug"],
        ascending=[False, False, False, True],
        kind="mergesort",
    )

    results: list[CareerMatchResult] = []
    for rank_idx, row in enumerate(df.itertuples(index=False), start=1):
        detail = details_by_slug[str(row.slug)]
        results.append(
            CareerMatchResult(
                career=detail["career"],
                rank=rank_idx,
                total_score=float(row.total_score),
                skill_score=float(row.skill_score),
                interest_score=float(row.interest_score),
                education_score=float(row.education_score),
                matched_skills=detail["matched"],
                missing_skills=detail["missing"],
                explanation=detail["explanation"],
            )
        )

    return results
