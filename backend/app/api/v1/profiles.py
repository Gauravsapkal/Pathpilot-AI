import uuid

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.profile import (
    ResumeAutofillApplyRequest,
    ResumeAutofillPreviewResponse,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.services import profile_service, resume_service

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


@router.post(
    "/me/autofill-preview",
    response_model=ResumeAutofillPreviewResponse,
    status_code=status.HTTP_200_OK,
)
async def preview_profile_autofill(
    request: Request,
    file: UploadFile | None = File(default=None),
    analysis_id: uuid.UUID | None = Form(default=None),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ResumeAutofillPreviewResponse:
    """Extract structured resume fields for review prior to saving to student profile."""
    enforce_rate_limit(
        request,
        scope="resume_autofill_preview",
        limit=15,
        window_seconds=3600,
        identifier=str(current_user.id),
    )
    file_bytes = await file.read() if file is not None else None
    filename = file.filename if file is not None else None
    preview = resume_service.preview_resume_autofill(
        db,
        current_user,
        file_bytes=file_bytes,
        filename=filename,
        analysis_id=analysis_id,
    )
    return ResumeAutofillPreviewResponse(data=preview, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/me/autofill-apply",
    response_model=StudentProfileResponse,
    status_code=status.HTTP_200_OK,
)
def apply_profile_autofill(
    payload: ResumeAutofillApplyRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Apply user-confirmed resume autofill fields safely into StudentProfile."""
    client_ip = request.client.host if request.client else None
    profile = profile_service.apply_resume_autofill(
        db, current_user, payload, client_ip=client_ip
    )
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
