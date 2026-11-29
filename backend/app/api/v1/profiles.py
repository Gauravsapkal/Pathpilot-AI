import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.profile import StudentProfileResponse, StudentProfileUpdate
from app.services import profile_service

router = APIRouter(prefix="/profiles", tags=["profiles"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/me", response_model=StudentProfileResponse, status_code=status.HTTP_200_OK)
def get_my_profile(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Retrieve the authenticated verified student's own profile."""
    profile = profile_service.get_or_create_profile(db, current_user)
    return StudentProfileResponse(
        data=profile_service.to_profile_payload(profile, current_user.email),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.put("/me", response_model=StudentProfileResponse, status_code=status.HTTP_200_OK)
def update_my_profile(
    payload: StudentProfileUpdate,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Update the authenticated verified student's profile and recompute completion %."""
    profile = profile_service.update_student_profile(db, current_user, payload)
    return StudentProfileResponse(
        data=profile_service.to_profile_payload(profile, current_user.email),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get("/{user_id}", response_model=StudentProfileResponse, status_code=status.HTTP_200_OK)
def get_profile_by_user_id(
    user_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Retrieve a student profile only if owner or administrator."""
    profile, email = profile_service.get_profile_for_actor(db, user_id, current_user)
    return StudentProfileResponse(
        data=profile_service.to_profile_payload(profile, email),
        meta=MetaInfo(request_id=_req_id(request)),
    )
