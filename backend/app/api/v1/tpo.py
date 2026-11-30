import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.v1.auth import _req_id, _set_refresh_cookie
from app.core.deps import get_current_tpo_profile, require_approved_tpo, require_roles
from app.core.rate_limit import rate_limit_dependency
from app.db.session import get_db
from app.models.auth import User
from app.models.tpo import TPOProfile
from app.schemas.auth import (
    AuthSessionPayload,
    AuthSessionResponse,
    LoginRequest,
    MessagePayload,
    MessageResponse,
    UserResponse,
)
from app.schemas.health import MetaInfo
from app.schemas.tpo import (
    TPODashboardResponse,
    TPOOpportunityCreate,
    TPOOpportunityListResponse,
    TPOOpportunityResponse,
    TPOOpportunityUpdate,
    TPOProfileResponse,
    TPOProfileUpdate,
    TPORegisterRequest,
)
from app.services import auth_service, tpo_opportunity_service, tpo_service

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


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/dashboard", response_model=TPODashboardResponse, status_code=status.HTTP_200_OK)
def get_tpo_dashboard(
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    tpo_profile: TPOProfile = Depends(get_current_tpo_profile),
    db: Session = Depends(get_db),
) -> TPODashboardResponse:
    """Return real PostgreSQL KPIs, performance, and recent activity for the signed-in TPO."""
    dashboard = tpo_opportunity_service.get_tpo_dashboard(db, current_user, tpo_profile)
    return TPODashboardResponse(data=dashboard, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/opportunities",
    response_model=TPOOpportunityListResponse,
    status_code=status.HTTP_200_OK,
)
def list_tpo_opportunities(
    request: Request,
    status_filter: str | None = Query(default=None, alias="status", max_length=20),
    opportunity_type: str | None = Query(default=None, max_length=30),
    q: str | None = Query(default=None, max_length=120),
    tpo_profile: TPOProfile = Depends(get_current_tpo_profile),
    db: Session = Depends(get_db),
) -> TPOOpportunityListResponse:
    """List opportunities owned strictly by the authenticated TPO."""
    items = tpo_opportunity_service.list_tpo_opportunities(
        db,
        tpo_profile,
        opportunity_status=status_filter,
        opportunity_type=opportunity_type,
        q=q,
    )
    return TPOOpportunityListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/opportunities",
    response_model=TPOOpportunityResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_tpo_opportunity(
    payload: TPOOpportunityCreate,
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    tpo_profile: TPOProfile = Depends(require_approved_tpo),
    db: Session = Depends(get_db),
) -> TPOOpportunityResponse:
    """Create a campus placement opportunity (draft by default, or published immediately)."""
    item = tpo_opportunity_service.create_opportunity(
        db, current_user, tpo_profile, payload, client_ip=_client_ip(request)
    )
    return TPOOpportunityResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/opportunities/{opportunity_id}",
    response_model=TPOOpportunityResponse,
    status_code=status.HTTP_200_OK,
)
def get_tpo_opportunity(
    opportunity_id: uuid.UUID,
    request: Request,
    tpo_profile: TPOProfile = Depends(get_current_tpo_profile),
    db: Session = Depends(get_db),
) -> TPOOpportunityResponse:
    """Fetch full details of an owned TPO opportunity."""
    item = tpo_opportunity_service.get_tpo_opportunity(db, tpo_profile, opportunity_id)
    return TPOOpportunityResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/opportunities/{opportunity_id}",
    response_model=TPOOpportunityResponse,
    status_code=status.HTTP_200_OK,
)
def update_tpo_opportunity(
    opportunity_id: uuid.UUID,
    payload: TPOOpportunityUpdate,
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    tpo_profile: TPOProfile = Depends(require_approved_tpo),
    db: Session = Depends(get_db),
) -> TPOOpportunityResponse:
    """Update an owned TPO opportunity (approved TPO only)."""
    item = tpo_opportunity_service.update_opportunity(
        db,
        current_user,
        tpo_profile,
        opportunity_id,
        payload,
        client_ip=_client_ip(request),
    )
    return TPOOpportunityResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/opportunities/{opportunity_id}/publish",
    response_model=TPOOpportunityResponse,
    status_code=status.HTTP_200_OK,
)
def publish_tpo_opportunity(
    opportunity_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    tpo_profile: TPOProfile = Depends(require_approved_tpo),
    db: Session = Depends(get_db),
) -> TPOOpportunityResponse:
    """Publish a draft/closed opportunity into student discovery after deadline validation."""
    item = tpo_opportunity_service.publish_opportunity(
        db, current_user, tpo_profile, opportunity_id, client_ip=_client_ip(request)
    )
    return TPOOpportunityResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/opportunities/{opportunity_id}/close",
    response_model=TPOOpportunityResponse,
    status_code=status.HTTP_200_OK,
)
def close_tpo_opportunity(
    opportunity_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    tpo_profile: TPOProfile = Depends(require_approved_tpo),
    db: Session = Depends(get_db),
) -> TPOOpportunityResponse:
    """Close a published opportunity so it is removed from student discovery."""
    item = tpo_opportunity_service.close_opportunity(
        db, current_user, tpo_profile, opportunity_id, client_ip=_client_ip(request)
    )
    return TPOOpportunityResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.delete(
    "/opportunities/{opportunity_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_tpo_opportunity(
    opportunity_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles("tpo")),
    tpo_profile: TPOProfile = Depends(require_approved_tpo),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete an owned TPO opportunity (approved TPO only)."""
    tpo_opportunity_service.delete_opportunity(
        db, current_user, tpo_profile, opportunity_id, client_ip=_client_ip(request)
    )
    return MessageResponse(
        data=MessagePayload(message="Opportunity deleted successfully"),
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
