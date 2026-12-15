import uuid

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.profile import (
    PortfolioSlugUpdateRequest,
    PublicPortfolioResponse,
    ResumeAutofillApplyRequest,
    ResumeAutofillPreviewResponse,
    SkillPortfolioVisibilityRequest,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.services import portfolio_service, profile_service, resume_service

router = APIRouter(prefix="/profiles", tags=["profiles"])
public_portfolio_router = APIRouter(tags=["public-portfolio"])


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


@router.patch(
    "/me/portfolio-slug",
    response_model=StudentProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_my_portfolio_slug(
    payload: PortfolioSlugUpdateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Claim, update, or disable the student's unique public portfolio URL slug."""
    profile = portfolio_service.update_portfolio_slug(db, current_user, payload.portfolio_slug)
    return StudentProfileResponse(
        data=profile_service.to_profile_payload(profile, current_user.email),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.patch(
    "/me/skills/{skill_id}/visibility",
    response_model=StudentProfileResponse,
    status_code=status.HTTP_200_OK,
)
def toggle_my_skill_visibility(
    skill_id: uuid.UUID,
    payload: SkillPortfolioVisibilityRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Toggle whether a skill is displayed on the student's public portfolio."""
    profile = portfolio_service.update_skill_portfolio_visibility(
        db, current_user, skill_id, payload.is_portfolio_visible
    )
    return StudentProfileResponse(
        data=profile_service.to_profile_payload(profile, current_user.email),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@public_portfolio_router.get(
    "/portfolio/{slug}",
    response_model=PublicPortfolioResponse,
    status_code=status.HTTP_200_OK,
)
def get_public_portfolio(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicPortfolioResponse:
    """Public unauthenticated endpoint returning non-PII portfolio showcase for a student slug."""
    data = portfolio_service.get_public_portfolio_by_slug(db, slug)
    return PublicPortfolioResponse(data=data, meta=MetaInfo(request_id=_req_id(request)))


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
