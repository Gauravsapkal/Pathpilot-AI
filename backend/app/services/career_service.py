import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ml.recommender import (
    ENGINE_TYPE,
    WEIGHTS_CONFIG,
    generate_career_recommendations,
)
from app.models.assessment import Assessment, AssessmentResult
from app.models.auth import User
from app.models.career import (
    Career,
    CareerSkill,
    RecommendationFeedback,
    RecommendationItem,
    RecommendationRun,
)
from app.models.profile import StudentProfile, StudentSkill
from app.schemas.career import (
    CareerDetailOut,
    CareerSkillOut,
    CareerSummaryOut,
    RecommendationFeedbackOut,
    RecommendationFeedbackRequest,
    RecommendationItemOut,
    RecommendationRunOut,
    RelatedCareerSummary,
)
from app.services.career_seed import CAREER_DATASET_VERSION, ensure_default_careers


def _split_skills(career: Career) -> tuple[list[CareerSkillOut], list[CareerSkillOut]]:
    req: list[CareerSkillOut] = []
    pref: list[CareerSkillOut] = []
    sorted_skills = sorted(
        career.skills,
        key=lambda cs: (-cs.weight, cs.skill.slug if cs.skill else ""),
    )
    for cs in sorted_skills:
        if cs.skill is None:
            continue
        item = CareerSkillOut(
            slug=cs.skill.slug,
            name=cs.skill.name,
            requirement_type=cs.requirement_type,
            target_proficiency=cs.target_proficiency,
            weight=cs.weight,
        )
        if cs.requirement_type == "required":
            req.append(item)
        else:
            pref.append(item)
    return req, pref


def to_career_summary(career: Career) -> CareerSummaryOut:
    req, pref = _split_skills(career)
    return CareerSummaryOut(
        id=career.id,
        slug=career.slug,
        title=career.title,
        category=career.category,
        description=career.description,
        min_education_level=career.min_education_level,
        experience_expectation=career.experience_expectation,
        required_skills=req,
        preferred_skills=pref,
        dataset_version=career.dataset_version,
    )


def list_careers(
    db: Session,
    q: str | None = None,
    category: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Career], int]:
    """List active careers with optional search and category filtering."""
    ensure_default_careers(db)
    careers = list(
        db.scalars(
            select(Career)
            .options(selectinload(Career.skills).selectinload(CareerSkill.skill))
            .where(Career.is_active.is_(True))
            .order_by(Career.title)
        ).all()
    )

    if category and category != "all":
        careers = [c for c in careers if c.category == category]
    if q and q.strip():
        needle = q.strip().lower()
        careers = [
            c
            for c in careers
            if needle in c.title.lower()
            or needle in c.description.lower()
            or any(needle in cs.skill.name.lower() for cs in c.skills if cs.skill is not None)
        ]

    total = len(careers)
    start = (page - 1) * page_size
    end = start + page_size
    return careers[start:end], total


def get_career_detail(db: Session, career_identifier: str) -> CareerDetailOut:
    """Fetch full career details by UUID or slug."""
    ensure_default_careers(db)
    query = select(Career).options(selectinload(Career.skills).selectinload(CareerSkill.skill))
    career: Career | None = None
    try:
        uid = uuid.UUID(career_identifier)
        career = db.scalar(query.where(Career.id == uid, Career.is_active.is_(True)))
    except ValueError:
        career = db.scalar(
            query.where(Career.slug == career_identifier, Career.is_active.is_(True))
        )

    if career is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Career not found")

    related_slugs = list(career.related_career_slugs or [])
    related_rows: list[RelatedCareerSummary] = []
    if related_slugs:
        related_careers = db.scalars(
            select(Career).where(Career.slug.in_(related_slugs), Career.is_active.is_(True))
        ).all()
        by_slug = {c.slug: c for c in related_careers}
        for r_slug in related_slugs:
            rc = by_slug.get(r_slug)
            if rc is not None:
                related_rows.append(
                    RelatedCareerSummary(
                        id=rc.id, slug=rc.slug, title=rc.title, category=rc.category
                    )
                )

    summary = to_career_summary(career)
    return CareerDetailOut(
        **summary.model_dump(),
        responsibilities=list(career.responsibilities or []),
        learning_resources=list(career.learning_resources or []),
        project_ideas=list(career.project_ideas or []),
        related_careers=related_rows,
    )


def to_recommendation_run_out(run: RecommendationRun) -> RecommendationRunOut:
    return RecommendationRunOut(
        id=run.id,
        assessment_id=run.assessment_id,
        engine_type=run.engine_type,
        dataset_version=run.dataset_version,
        weights_config=dict(run.weights_config or {}),
        created_at=run.created_at,
        items=[
            RecommendationItemOut(
                id=item.id,
                career_id=item.career_id,
                career_slug=item.career.slug,
                career_title=item.career.title,
                career_category=item.career.category,
                rank=item.rank,
                total_score=item.total_score,
                skill_score=item.skill_score,
                interest_score=item.interest_score,
                education_score=item.education_score,
                matched_skills=list(item.matched_skills or []),
                missing_skills=list(item.missing_skills or []),
                explanation=list(item.explanation or []),
                related_career_slugs=list(item.career.related_career_slugs or []),
            )
            for item in run.items
            if item.career is not None
        ],
    )


def generate_and_save_recommendations(db: Session, user: User) -> RecommendationRun:
    """Compute deterministic recommendations from actual profile + assessment and persist run."""
    ensure_default_careers(db)
    careers = list(
        db.scalars(
            select(Career)
            .options(selectinload(Career.skills).selectinload(CareerSkill.skill))
            .where(Career.is_active.is_(True))
        ).all()
    )

    profile = db.scalar(
        select(StudentProfile)
        .options(selectinload(StudentProfile.skills).selectinload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )

    latest_result = db.scalar(
        select(AssessmentResult)
        .join(Assessment, Assessment.id == AssessmentResult.assessment_id)
        .where(AssessmentResult.user_id == user.id, Assessment.status == "submitted")
        .order_by(AssessmentResult.created_at.desc())
    )

    domain_scores = dict(latest_result.domain_scores or {}) if latest_result else None
    ranked = generate_career_recommendations(
        careers=careers,
        profile=profile,
        assessment_domain_scores=domain_scores,
    )

    run = RecommendationRun(
        user_id=user.id,
        assessment_id=latest_result.assessment_id if latest_result else None,
        engine_type=ENGINE_TYPE,
        dataset_version=CAREER_DATASET_VERSION,
        weights_config=WEIGHTS_CONFIG,
    )
    db.add(run)
    db.flush()

    for match in ranked:
        db.add(
            RecommendationItem(
                run_id=run.id,
                career_id=match.career.id,
                rank=match.rank,
                total_score=match.total_score,
                skill_score=match.skill_score,
                interest_score=match.interest_score,
                education_score=match.education_score,
                matched_skills=match.matched_skills,
                missing_skills=match.missing_skills,
                explanation=match.explanation,
            )
        )

    db.commit()
    loaded = db.scalar(
        select(RecommendationRun)
        .options(selectinload(RecommendationRun.items).selectinload(RecommendationItem.career))
        .where(RecommendationRun.id == run.id)
    )
    assert loaded is not None
    return loaded


def get_my_recommendation_runs(db: Session, user: User) -> list[RecommendationRun]:
    """Return recommendation history for the authenticated student."""
    return list(
        db.scalars(
            select(RecommendationRun)
            .options(selectinload(RecommendationRun.items).selectinload(RecommendationItem.career))
            .where(RecommendationRun.user_id == user.id)
            .order_by(RecommendationRun.created_at.desc())
            .limit(10)
        ).all()
    )


def submit_recommendation_feedback(
    db: Session, user: User, payload: RecommendationFeedbackRequest
) -> RecommendationFeedbackOut:
    """Save or update explicit student feedback on an owned recommendation run."""
    run = db.get(RecommendationRun, payload.run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation run not found"
        )
    if run.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot submit feedback on another student's recommendation run",
        )
    career = db.get(Career, payload.career_id)
    if career is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Career not found")

    existing = db.scalar(
        select(RecommendationFeedback).where(
            RecommendationFeedback.run_id == payload.run_id,
            RecommendationFeedback.user_id == user.id,
            RecommendationFeedback.career_id == payload.career_id,
        )
    )
    if existing is not None:
        existing.rating = payload.rating
        existing.feedback_text = payload.feedback_text
        record = existing
    else:
        record = RecommendationFeedback(
            run_id=payload.run_id,
            user_id=user.id,
            career_id=payload.career_id,
            rating=payload.rating,
            feedback_text=payload.feedback_text,
        )
        db.add(record)

    db.commit()
    db.refresh(record)
    return RecommendationFeedbackOut(
        id=record.id,
        run_id=record.run_id,
        career_id=record.career_id,
        rating=record.rating,
        feedback_text=record.feedback_text,
        created_at=record.created_at,
    )
