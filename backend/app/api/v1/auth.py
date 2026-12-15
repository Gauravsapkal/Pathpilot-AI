from typing import Literal

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, get_optional_user, verify_cookie_origin
from app.core.rate_limit import rate_limit_dependency
from app.db.session import get_db
from app.models.auth import User
from app.schemas.auth import (
    AuthSessionPayload,
    AuthSessionResponse,
    EmailOnlyRequest,
    LoginRequest,
    MessagePayload,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.schemas.health import MetaInfo
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "pathpilot_refresh"


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path=f"{settings.api_v1_prefix}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=f"{settings.api_v1_prefix}/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_dependency("auth_register", limit=10, window_seconds=60))],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Register a new student account and trigger email verification."""
    user = auth_service.register_student(db, payload)
    return UserResponse(
        data=auth_service.to_user_public(user),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post("/verify-email", response_model=UserResponse, status_code=status.HTTP_200_OK)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Verify email ownership using a single-use verification token."""
    user = auth_service.verify_email_token(db, payload.token)
    return UserResponse(
        data=auth_service.to_user_public(user),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_dependency("auth_resend", limit=5, window_seconds=60))],
)
def resend_verification(
    payload: EmailOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Resend verification email with uniform non-enumerating response."""
    auth_service.resend_verification_email(db, payload.email)
    return MessageResponse(
        data=MessagePayload(
            message="If the account exists and is unverified, a verification email has been sent."
        ),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_dependency("auth_login", limit=10, window_seconds=60))],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Authenticate credentials and issue access token + HttpOnly refresh cookie."""
    user = auth_service.authenticate_user(db, payload.email, payload.password)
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


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_cookie_origin)],
)
def refresh_session(
    request: Request,
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Rotate HttpOnly refresh cookie and return fresh short-lived access token."""
    if not refresh_cookie:
        _clear_refresh_cookie(response)
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session cookie is missing",
        )

    client_ip = request.client.host if request.client else None
    try:
        user, access_token, new_refresh, expires_in = auth_service.rotate_refresh_token(
            db=db,
            raw_refresh_token=refresh_cookie,
            user_agent=request.headers.get("user-agent"),
            ip_address=client_ip,
        )
    except Exception:
        _clear_refresh_cookie(response)
        raise

    _set_refresh_cookie(response, new_refresh)
    return AuthSessionResponse(
        data=AuthSessionPayload(
            access_token=access_token,
            expires_in=expires_in,
            user=auth_service.to_user_public(user),
        ),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_cookie_origin)],
)
def logout(
    request: Request,
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke refresh token session and clear cookie."""
    auth_service.revoke_refresh_token(db, refresh_cookie)
    _clear_refresh_cookie(response)
    return MessageResponse(
        data=MessagePayload(message="Logged out successfully"),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_dependency("auth_forgot", limit=5, window_seconds=60))],
)
def forgot_password(
    payload: EmailOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Trigger password reset email with uniform non-enumerating response."""
    auth_service.request_password_reset(db, payload.email)
    return MessageResponse(
        data=MessagePayload(
            message="If an account matches that email, a password reset link has been dispatched."
        ),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.post("/reset-password", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Complete password reset using a valid single-use token."""
    auth_service.reset_password(db, payload.token, payload.new_password)
    return MessageResponse(
        data=MessagePayload(message="Password updated successfully. Please sign in again."),
        meta=MetaInfo(request_id=_req_id(request)),
    )


class OAuthExchangeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=2000)
    state: str = Field(min_length=10, max_length=2000)
    redirect_uri: str | None = Field(default=None, max_length=500)


@router.get("/oauth/providers", status_code=status.HTTP_200_OK)
def get_oauth_providers(request: Request) -> dict[str, object]:
    """Report which social OAuth providers are configured on this server."""
    return {
        "data": oauth_service.get_oauth_providers_status(),
        "meta": MetaInfo(request_id=_req_id(request)),
    }


@router.get("/oauth/connections", status_code=status.HTTP_200_OK)
def list_my_oauth_connections(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List external OAuth accounts connected to the signed-in user."""
    items = oauth_service.list_user_connections(db, current_user)
    return {"data": items, "meta": MetaInfo(request_id=_req_id(request))}


@router.get("/oauth/{provider}", status_code=status.HTTP_200_OK)
def start_oauth_authorize(
    provider: Literal["github", "google"],
    request: Request,
    redirect_uri: str | None = Query(default=None, max_length=500),
    link_account: bool = Query(default=False),
    optional_user: User | None = Depends(get_optional_user),
) -> dict[str, object]:
    """Generate signed OAuth authorization URL for GitHub or Google sign-in/linking."""
    link_uid = optional_user.id if (link_account and optional_user is not None) else None
    data = oauth_service.build_authorize_url(
        provider, redirect_uri=redirect_uri, link_user_id=link_uid
    )
    return {"data": data, "meta": MetaInfo(request_id=_req_id(request))}


@router.post(
    "/oauth/{provider}/exchange",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
)
def exchange_oauth_code(
    provider: Literal["github", "google"],
    payload: OAuthExchangeRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Exchange OAuth authorization code + CSRF state and issue PathPilot session tokens."""
    user = oauth_service.exchange_oauth_code(
        db,
        provider,
        code=payload.code,
        state=payload.state,
        redirect_uri=payload.redirect_uri,
    )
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


@router.delete(
    "/oauth/{provider}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def disconnect_oauth_connection(
    provider: Literal["github", "google"],
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Disconnect a linked OAuth provider from the authenticated account."""
    oauth_service.disconnect_oauth_provider(db, current_user, provider)
    return MessageResponse(
        data=MessagePayload(message=f"{provider.title()} account disconnected"),
        meta=MetaInfo(request_id=_req_id(request)),
    )
