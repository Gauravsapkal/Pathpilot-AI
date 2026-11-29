import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.roadmap import (
    GenerateRoadmapRequest,
    ProgressSummaryResponse,
    RoadmapListResponse,
    RoadmapResponse,
    SkillGapResponse,
    TaskToggleRequest,
)
from app.services import roadmap_service

router = APIRouter(tags=["skill-gaps-and-roadmaps"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/skill-gaps", response_model=SkillGapResponse, status_code=status.HTTP_200_OK)
def get_skill_gaps(
    request: Request,
    career_ids: str = Query(
        ...,
        min_length=1,
        description="Comma-separated career UUIDs or slugs (1 to 3 careers)",
    ),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SkillGapResponse:
    """Compare student profile skills against 1 to 3 selected careers."""
    identifiers = [item.strip() for item in career_ids.split(",") if item.strip()]
    analysis = roadmap_service.analyze_skill_gaps(db, current_user, identifiers)
    return SkillGapResponse(data=analysis, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/roadmaps/generate", response_model=RoadmapResponse, status_code=status.HTTP_200_OK
)
def generate_roadmap(
    payload: GenerateRoadmapRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RoadmapResponse:
    """Generate and persist a personalized learning roadmap."""
    roadmap = roadmap_service.generate_personalized_roadmap(
        db=db,
        user=current_user,
        career_identifier=payload.career_id,
        weekly_hours=payload.weekly_hours,
    )
    return RoadmapResponse(
        data=roadmap_service.to_roadmap_out(roadmap),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get("/roadmaps/me", response_model=RoadmapListResponse, status_code=status.HTTP_200_OK)
def list_my_roadmaps(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RoadmapListResponse:
    """List roadmaps owned by the authenticated student."""
    roadmaps = roadmap_service.list_my_roadmaps(db, current_user)
    return RoadmapListResponse(
        data=[roadmap_service.to_roadmap_out(r) for r in roadmaps],
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get(
    "/roadmaps/{roadmap_id}", response_model=RoadmapResponse, status_code=status.HTTP_200_OK
)
def get_roadmap(
    roadmap_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RoadmapResponse:
    """Fetch full milestone and task tree for an owned roadmap."""
    roadmap = roadmap_service.get_owned_roadmap(db, roadmap_id, current_user)
    return RoadmapResponse(
        data=roadmap_service.to_roadmap_out(roadmap),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.patch(
    "/roadmaps/{roadmap_id}/tasks/{task_id}",
    response_model=RoadmapResponse,
    status_code=status.HTTP_200_OK,
)
def toggle_roadmap_task(
    roadmap_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: TaskToggleRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RoadmapResponse:
    """Toggle task completion and atomically recompute roadmap progress."""
    roadmap = roadmap_service.toggle_roadmap_task(
        db=db,
        roadmap_id=roadmap_id,
        task_id=task_id,
        is_completed=payload.is_completed,
        user=current_user,
    )
    return RoadmapResponse(
        data=roadmap_service.to_roadmap_out(roadmap),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get("/progress/me", response_model=ProgressSummaryResponse, status_code=status.HTTP_200_OK)
def get_my_progress(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ProgressSummaryResponse:
    """Return aggregated dashboard and skill history metrics from PostgreSQL."""
    summary = roadmap_service.get_student_progress_summary(db, current_user)
    return ProgressSummaryResponse(data=summary, meta=MetaInfo(request_id=_req_id(request)))
