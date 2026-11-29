import uuid

from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.assessment import (
    AssessmentDetailResponse,
    AssessmentHistoryResponse,
    QuestionsListResponse,
    SaveResponsesRequest,
    StartAssessmentRequest,
)
from app.schemas.health import MetaInfo
from app.services import assessment_service

router = APIRouter(prefix="/assessments", tags=["assessments"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/questions", response_model=QuestionsListResponse, status_code=status.HTTP_200_OK)
def get_assessment_questions(
    request: Request,
    _: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> QuestionsListResponse:
    """Return active structured career assessment question bank."""
    questions = assessment_service.get_active_questions(db)
    return QuestionsListResponse(
        data=[assessment_service.to_question_out(q) for q in questions],
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post("", response_model=AssessmentDetailResponse, status_code=status.HTTP_200_OK)
def start_or_resume_assessment(
    request: Request,
    payload: StartAssessmentRequest = Body(default_factory=StartAssessmentRequest),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> AssessmentDetailResponse:
    """Start a new assessment or resume the student's active in-progress session."""
    assessment, total = assessment_service.start_or_resume_assessment(
        db=db, user=current_user, force_new=payload.force_new
    )
    return AssessmentDetailResponse(
        data=assessment_service.to_assessment_detail_out(assessment, total),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get("/me", response_model=AssessmentHistoryResponse, status_code=status.HTTP_200_OK)
def list_my_assessments(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> AssessmentHistoryResponse:
    """List authenticated student's assessment history and results."""
    assessments, total = assessment_service.list_my_assessments(db, current_user)
    return AssessmentHistoryResponse(
        data=[assessment_service.to_assessment_detail_out(a, total) for a in assessments],
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get(
    "/{assessment_id}", response_model=AssessmentDetailResponse, status_code=status.HTTP_200_OK
)
def get_assessment(
    assessment_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> AssessmentDetailResponse:
    """Fetch a specific assessment and result breakdown owned by the student."""
    assessment, total = assessment_service.get_assessment_detail(db, assessment_id, current_user)
    return AssessmentDetailResponse(
        data=assessment_service.to_assessment_detail_out(assessment, total),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.put(
    "/{assessment_id}/responses",
    response_model=AssessmentDetailResponse,
    status_code=status.HTTP_200_OK,
)
def save_responses(
    assessment_id: uuid.UUID,
    payload: SaveResponsesRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> AssessmentDetailResponse:
    """Save partial or complete assessment responses for save-and-resume."""
    assessment, total = assessment_service.save_assessment_responses(
        db=db, assessment_id=assessment_id, user=current_user, payload=payload
    )
    return AssessmentDetailResponse(
        data=assessment_service.to_assessment_detail_out(assessment, total),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/{assessment_id}/submit",
    response_model=AssessmentDetailResponse,
    status_code=status.HTTP_200_OK,
)
def submit_assessment(
    assessment_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> AssessmentDetailResponse:
    """Validate completeness, deterministically score, and finalize the assessment."""
    assessment, total = assessment_service.submit_assessment(
        db=db, assessment_id=assessment_id, user=current_user
    )
    return AssessmentDetailResponse(
        data=assessment_service.to_assessment_detail_out(assessment, total),
        meta=MetaInfo(request_id=_req_id(request)),
    )
