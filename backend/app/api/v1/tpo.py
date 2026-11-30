from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.v1.auth import _req_id, _set_refresh_cookie
from app.core.deps import require_roles
from app.core.rate_limit import rate_limit_dependency
from app.db.session import get_db
from app.models.auth import User
from app.schemas.auth import (
    AuthSessionPayload,
    AuthSessionResponse,
    LoginRequest,
    UserResponse,
)
from app.schemas.health import MetaInfo
from app.schemas.tpo import (
    TPOProfileResponse,
    TPOProfileUpdate,
    TPORegisterRequest,
)
from app.services import auth_service, tpo_service

router = APIRouter(prefix="/tpo", tags=["tpo-portal"])


@router.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_dependency("tpo_register", limit=10, window_seconds=60))],
)
def register_tpo(
    payload: TPORegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Register a new TPO institutional account pending email verification and admin approval."""
    user, tpo_profile = tpo_service.register_tpo(db, payload)
    user_payload = auth_service.to_user_public(user)
    user_payload.tpo_approval_status = tpo_profile.approval_status  # type: ignore[assignment]
    return UserResponse(data=user_payload, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/auth/login",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_dependency("tpo_login", limit=10, window_seconds=60))],
)
def login_tpo(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Authenticate TPO credentials and issue access token + HttpOnly refresh cookie."""
    user = tpo_service.authenticate_tpo(db, payload.email, payload.password)
    client_ip = request.client.host if request.client else None
    access_token, raw_refresh, expires_in = auth_service.issue_session_tokens(
        db=db,
        user=user,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )
    _set_refresh_cookie(response, raw_refresh)
    return AuthSessionResponse(
        data=AuthSessionPayload(
            access_token=access_token,
            expires_in=expires_in,
            user=auth_service.to_user_public(user),
        ),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get("/profile/me", response_model=TPOProfileResponse, status_code=status.HTTP_200_OK)
def get_my_tpo_profile(
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    db: Session = Depends(get_db),
) -> TPOProfileResponse:
    """Return authenticated TPO institutional profile and approval state."""
    profile = tpo_service.get_tpo_profile_by_user(db, current_user)
    return TPOProfileResponse(
        data=tpo_service.to_tpo_profile_payload(profile),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.patch("/profile/me", response_model=TPOProfileResponse, status_code=status.HTTP_200_OK)
def update_my_tpo_profile(
    payload: TPOProfileUpdate,
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    db: Session = Depends(get_db),
) -> TPOProfileResponse:
    """Update authenticated TPO non-privilege institutional details."""
    profile = tpo_service.update_tpo_profile(db, current_user, payload)
    return TPOProfileResponse(
        data=tpo_service.to_tpo_profile_payload(profile),
        meta=MetaInfo(request_id=_req_id(request)),
    )
