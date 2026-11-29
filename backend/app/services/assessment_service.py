import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    AssessmentResponse,
    AssessmentResult,
)
from app.models.auth import User
from app.schemas.assessment import (
    AssessmentDetailOut,
    AssessmentOptionOut,
    AssessmentQuestionOut,
    AssessmentResultOut,
    ResponseItemOut,
    SaveResponsesRequest,
    TopDomainOut,
)
from app.services.assessment_scoring import (
    score_assessment,
    validate_response_against_question,
)
from app.services.assessment_seed import ensure_default_assessment_questions


def get_active_questions(db: Session) -> list[AssessmentQuestion]:
    """Return active ordered assessment questions (ensuring defaults exist)."""
    ensure_default_assessment_questions(db)
    return list(
        db.scalars(
            select(AssessmentQuestion)
            .options(selectinload(AssessmentQuestion.options))
            .where(AssessmentQuestion.is_active.is_(True))
            .order_by(AssessmentQuestion.display_order)
        ).all()
    )


def to_question_out(question: AssessmentQuestion) -> AssessmentQuestionOut:
    return AssessmentQuestionOut(
        id=question.id,
        code=question.code,
        category=question.category,
        prompt=question.prompt,
        question_type=question.question_type,  # type: ignore[arg-type]
        is_required=question.is_required,
        min_rating=question.min_rating,
        max_rating=question.max_rating,
        max_selections=question.max_selections,
        display_order=question.display_order,
        options=[
            AssessmentOptionOut(
                id=opt.id,
                label=opt.label,
                value=opt.value,
                display_order=opt.display_order,
            )
            for opt in question.options
        ],
    )


def to_assessment_detail_out(
    assessment: Assessment, total_questions: int
) -> AssessmentDetailOut:
    result_out: AssessmentResultOut | None = None
    if assessment.result is not None:
        result_out = AssessmentResultOut(
            id=assessment.result.id,
            assessment_id=assessment.result.assessment_id,
            domain_scores=dict(assessment.result.domain_scores or {}),
            top_domains=[
                TopDomainOut.model_validate(item) for item in (assessment.result.top_domains or [])
            ],
            learning_profile=dict(assessment.result.learning_profile or {}),
            scoring_version=assessment.result.scoring_version,
            created_at=assessment.result.created_at,
        )

    return AssessmentDetailOut(
        id=assessment.id,
        status=assessment.status,  # type: ignore[arg-type]
        current_step=assessment.current_step,
        started_at=assessment.started_at,
        submitted_at=assessment.submitted_at,
        answered_count=len(assessment.responses),
        total_questions=total_questions,
        responses=[
            ResponseItemOut(
                question_id=r.question_id,
                selected_option_ids=[uuid.UUID(opt_id) for opt_id in (r.selected_option_ids or [])],
                rating_value=r.rating_value,
                updated_at=r.updated_at,
            )
            for r in assessment.responses
        ],
        result=result_out,
    )


def _load_owned_assessment(
    db: Session, assessment_id: uuid.UUID, user: User
) -> Assessment:
    assessment = db.scalar(
        select(Assessment)
        .options(selectinload(Assessment.responses), selectinload(Assessment.result))
        .where(Assessment.id == assessment_id)
    )
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    if assessment.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this assessment",
        )
    return assessment


def start_or_resume_assessment(
    db: Session, user: User, force_new: bool = False
) -> tuple[Assessment, int]:
    """Return latest in-progress assessment or start a fresh one."""
    questions = get_active_questions(db)
    if not force_new:
        existing = db.scalar(
            select(Assessment)
            .options(selectinload(Assessment.responses), selectinload(Assessment.result))
            .where(Assessment.user_id == user.id, Assessment.status == "in_progress")
            .order_by(Assessment.started_at.desc())
        )
        if existing is not None:
            return existing, len(questions)

    assessment = Assessment(user_id=user.id, status="in_progress", current_step=0)
    db.add(assessment)
    db.commit()
    return _load_owned_assessment(db, assessment.id, user), len(questions)


def save_assessment_responses(
    db: Session,
    assessment_id: uuid.UUID,
    user: User,
    payload: SaveResponsesRequest,
) -> tuple[Assessment, int]:
    """Validate and persist partial or complete responses for save-and-resume."""
    assessment = _load_owned_assessment(db, assessment_id, user)
    if assessment.status == "submitted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Submitted assessments cannot be modified",
        )

    questions = get_active_questions(db)
    question_map = {q.id: q for q in questions}
    existing_by_qid = {r.question_id: r for r in assessment.responses}

    for item in payload.responses:
        question = question_map.get(item.question_id)
        if question is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unknown or inactive question_id: {item.question_id}",
            )
        try:
            normalized_options = validate_response_against_question(
                question=question,
                selected_option_ids=[str(oid) for oid in item.selected_option_ids],
                rating_value=item.rating_value,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

        existing_resp = existing_by_qid.get(item.question_id)
        if existing_resp is not None:
            existing_resp.selected_option_ids = normalized_options
            existing_resp.rating_value = item.rating_value
        else:
            db.add(
                AssessmentResponse(
                    assessment_id=assessment.id,
                    question_id=item.question_id,
                    selected_option_ids=normalized_options,
                    rating_value=item.rating_value,
                )
            )

    assessment.current_step = payload.current_step
    db.commit()
    return _load_owned_assessment(db, assessment.id, user), len(questions)


def submit_assessment(
    db: Session, assessment_id: uuid.UUID, user: User
) -> tuple[Assessment, int]:
    """Validate completeness, deterministically score responses, and persist result."""
    assessment = _load_owned_assessment(db, assessment_id, user)
    if assessment.status == "submitted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment has already been submitted",
        )

    questions = get_active_questions(db)
    responses_by_qid = {r.question_id: r for r in assessment.responses}

    missing_codes: list[str] = []
    for q in questions:
        if q.is_required:
            resp = responses_by_qid.get(q.id)
            if resp is None:
                missing_codes.append(q.code)
                continue
            try:
                validate_response_against_question(
                    q, list(resp.selected_option_ids or []), resp.rating_value
                )
            except ValueError:
                missing_codes.append(q.code)

    if missing_codes:
        joined = ", ".join(missing_codes)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Assessment is incomplete. Missing or invalid answers for: {joined}",
        )

    scored = score_assessment(questions, list(assessment.responses))
    now = datetime.now(UTC)
    assessment.status = "submitted"
    assessment.submitted_at = now
    assessment.current_step = len(questions)

    result = AssessmentResult(
        assessment_id=assessment.id,
        user_id=user.id,
        domain_scores=scored.domain_scores,
        top_domains=scored.top_domains,
        learning_profile=scored.learning_profile,
        scoring_version=scored.scoring_version,
    )
    db.add(result)
    db.commit()
    return _load_owned_assessment(db, assessment.id, user), len(questions)


def list_my_assessments(db: Session, user: User) -> tuple[list[Assessment], int]:
    """List student's assessment history ordered most-recent first."""
    questions = get_active_questions(db)
    assessments = list(
        db.scalars(
            select(Assessment)
            .options(selectinload(Assessment.responses), selectinload(Assessment.result))
            .where(Assessment.user_id == user.id)
            .order_by(Assessment.started_at.desc())
        ).all()
    )
    return assessments, len(questions)


def get_assessment_detail(
    db: Session, assessment_id: uuid.UUID, user: User
) -> tuple[Assessment, int]:
    """Fetch specific assessment owned by the current student."""
    questions = get_active_questions(db)
    assessment = _load_owned_assessment(db, assessment_id, user)
    return assessment, len(questions)
