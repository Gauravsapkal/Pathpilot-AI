from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from app.models.assessment import AssessmentQuestion, AssessmentResponse

SCORING_VERSION = "v1.0"

DOMAIN_LABELS: dict[str, str] = {
    "programming": "Software & Programming",
    "data_analytics": "Data & Analytics",
    "ai_ml": "AI & Machine Learning",
    "design_ux": "Design & Frontend UX",
    "cybersecurity": "Cybersecurity",
    "cloud_infra": "Cloud & Infrastructure",
    "problem_solving": "Analytical Problem Solving",
    "technical_building": "Technical Systems Building",
}


@dataclass(frozen=True)
class ScoredAssessment:
    domain_scores: dict[str, float]
    top_domains: list[dict[str, Any]]
    learning_profile: dict[str, str]
    scoring_version: str = SCORING_VERSION


def validate_response_against_question(
    question: AssessmentQuestion,
    selected_option_ids: list[str],
    rating_value: int | None,
) -> list[str]:
    """Validate an individual answer against question rules and return normalized option IDs."""
    valid_option_ids = {str(opt.id) for opt in question.options}
    deduped_options = list(dict.fromkeys(selected_option_ids))

    if question.question_type == "single_choice":
        if rating_value is not None:
            raise ValueError(f"Question '{question.code}' does not accept a rating value")
        if len(deduped_options) != 1:
            raise ValueError(f"Question '{question.code}' requires exactly one selected option")
        if deduped_options[0] not in valid_option_ids:
            raise ValueError(f"Invalid option selected for question '{question.code}'")
        return deduped_options

    if question.question_type == "multi_select":
        if rating_value is not None:
            raise ValueError(f"Question '{question.code}' does not accept a rating value")
        if not deduped_options:
            raise ValueError(f"Question '{question.code}' requires at least one selected option")
        max_sel = question.max_selections or len(valid_option_ids)
        if len(deduped_options) > max_sel:
            raise ValueError(
                f"Question '{question.code}' allows at most {max_sel} selected options"
            )
        if any(opt_id not in valid_option_ids for opt_id in deduped_options):
            raise ValueError(f"Invalid option selected for question '{question.code}'")
        return deduped_options

    if question.question_type == "rating_scale":
        if deduped_options:
            raise ValueError(f"Question '{question.code}' does not accept option IDs")
        min_r = question.min_rating if question.min_rating is not None else 1
        max_r = question.max_rating if question.max_rating is not None else 5
        if rating_value is None or not (min_r <= rating_value <= max_r):
            raise ValueError(
                f"Question '{question.code}' requires a rating between {min_r} and {max_r}"
            )
        return []

    raise ValueError(f"Unsupported question type '{question.question_type}'")


def score_assessment(
    questions: list[AssessmentQuestion],
    responses: list[AssessmentResponse],
) -> ScoredAssessment:
    """Deterministically score student assessment responses into 0-100 domain scores."""
    response_by_qid = {str(r.question_id): r for r in responses}
    earned: dict[str, float] = defaultdict(float)
    maximum: dict[str, float] = defaultdict(float)
    learning_profile: dict[str, str] = {}

    for question in questions:
        if not question.is_active:
            continue

        option_map = {str(opt.id): opt for opt in question.options}
        resp = response_by_qid.get(str(question.id))

        if question.question_type == "single_choice":
            # Max achievable per domain is the largest option score for that domain
            domain_max_for_q: dict[str, float] = defaultdict(float)
            for opt in question.options:
                for domain, weight in (opt.score_vector or {}).items():
                    if weight > domain_max_for_q[domain]:
                        domain_max_for_q[domain] = float(weight)
            for domain, max_w in domain_max_for_q.items():
                maximum[domain] += max_w

            if resp and resp.selected_option_ids:
                chosen = option_map.get(resp.selected_option_ids[0])
                if chosen is not None:
                    for domain, weight in (chosen.score_vector or {}).items():
                        earned[domain] += float(weight)
                    if question.code == "q09_learning_preference":
                        learning_profile["learning_style"] = chosen.label
                    elif question.code == "q10_career_goal":
                        learning_profile["career_goal"] = chosen.label

        elif question.question_type == "multi_select":
            max_sel = question.max_selections or len(question.options)
            for domain in DOMAIN_LABELS:
                weights = sorted(
                    [float((opt.score_vector or {}).get(domain, 0.0)) for opt in question.options],
                    reverse=True,
                )
                maximum[domain] += sum(weights[:max_sel])

            if resp and resp.selected_option_ids:
                for opt_id in resp.selected_option_ids:
                    chosen = option_map.get(opt_id)
                    if chosen is not None:
                        for domain, weight in (chosen.score_vector or {}).items():
                            earned[domain] += float(weight)

        elif question.question_type == "rating_scale":
            min_r = question.min_rating if question.min_rating is not None else 1
            max_r = question.max_rating if question.max_rating is not None else 5
            for domain, weight in (question.domain_weights or {}).items():
                maximum[domain] += float(weight)

            if resp and resp.rating_value is not None:
                span = max(1, max_r - min_r)
                normalized_rating = max(0.0, min(1.0, (resp.rating_value - min_r) / span))
                for domain, weight in (question.domain_weights or {}).items():
                    earned[domain] += float(weight) * normalized_rating

    domain_scores: dict[str, float] = {}
    for domain in sorted(DOMAIN_LABELS):
        denom = maximum.get(domain, 0.0)
        raw_pct = (earned.get(domain, 0.0) / denom) * 100.0 if denom > 0 else 0.0
        domain_scores[domain] = round(max(0.0, min(100.0, raw_pct)), 1)

    ranked = sorted(
        domain_scores.items(),
        key=lambda item: (-item[1], item[0]),
    )
    top_domains = [
        {"domain": domain, "label": DOMAIN_LABELS[domain], "score": score}
        for domain, score in ranked[:4]
    ]

    return ScoredAssessment(
        domain_scores=domain_scores,
        top_domains=top_domains,
        learning_profile=learning_profile,
        scoring_version=SCORING_VERSION,
    )
