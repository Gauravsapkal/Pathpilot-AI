from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.career import (
    RecommendationFeedbackRequest,
    RecommendationFeedbackResponse,
    RecommendationHistoryResponse,
    RecommendationRunResponse,
)
from app.schemas.health import MetaInfo
from app.services import career_service

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.post("/generate", response_model=RecommendationRunResponse, status_code=status.HTTP_200_OK)
def generate_recommendations(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RecommendationRunResponse:
    """Generate deterministic weighted career recommendations for the current student."""
    run = career_service.generate_and_save_recommendations(db, current_user)
    return RecommendationRunResponse(
        data=career_service.to_recommendation_run_out(run),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get("/me", response_model=RecommendationHistoryResponse, status_code=status.HTTP_200_OK)
def get_my_recommendations(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RecommendationHistoryResponse:
    """Return latest and historical recommendation runs for the current student."""
    runs = career_service.get_my_recommendation_runs(db, current_user)
    return RecommendationHistoryResponse(
        data=[career_service.to_recommendation_run_out(r) for r in runs],
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/feedback", response_model=RecommendationFeedbackResponse, status_code=status.HTTP_200_OK
)
def submit_feedback(
    payload: RecommendationFeedbackRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RecommendationFeedbackResponse:
    """Collect student feedback rating on a recommendation item."""
    saved = career_service.submit_recommendation_feedback(db, current_user, payload)
    return RecommendationFeedbackResponse(
        data=saved,
        meta=MetaInfo(request_id=_req_id(request)),
    )
