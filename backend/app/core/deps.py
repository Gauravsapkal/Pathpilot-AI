import uuid
from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.auth import User
from app.models.tpo import TPOProfile

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate Bearer JWT access token and return active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable",
        )
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Return active User if a valid Bearer token is present, otherwise None."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError):
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def require_verified_user(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated account has completed email verification."""
    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification is required before accessing this resource",
        )
    return current_user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Enforce server-side role-based access control."""

    def _role_guard(current_user: User = Depends(require_verified_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return current_user

    return _role_guard


def get_current_tpo_profile(
    current_user: User = Depends(require_roles("tpo")),
    db: Session = Depends(get_db),
) -> TPOProfile:
    """Resolve verified TPO user's institutional placement profile."""
    profile = db.scalar(select(TPOProfile).where(TPOProfile.user_id == current_user.id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="TPO institutional profile is missing",
        )
    return profile


def require_approved_tpo(
    profile: TPOProfile = Depends(get_current_tpo_profile),
) -> TPOProfile:
    """Enforce admin approval before a TPO can manage placement opportunities."""
    if profile.approval_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "TPO account requires administrator approval before publishing or "
                f"managing opportunities (current status: {profile.approval_status})"
            ),
        )
    return profile


def verify_cookie_origin(request: Request) -> None:
    """Validate Origin/Referer on cookie-authenticated endpoints against ALLOWED_ORIGINS."""
    origin = request.headers.get("origin")
    if not origin:
        return
    settings = get_settings()
    if origin not in settings.allowed_origins_list:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not permitted for cookie session operation",
        )
