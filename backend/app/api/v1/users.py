import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.auth import User
from app.schemas.auth import (
    AdminUserRoleUpdate,
    UserPreferencesUpdate,
    UserResponse,
    UsersListResponse,
)
from app.schemas.health import MetaInfo
from app.services import admin_service, auth_service

router = APIRouter(prefix="/users", tags=["users"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
def get_me(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return authenticated user account metadata."""
    return UserResponse(
        data=auth_service.to_user_public(current_user),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.patch("/me/preferences", response_model=UserResponse, status_code=status.HTTP_200_OK)
def update_my_preferences(
    payload: UserPreferencesUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update explicit AI data consent preference for the current user."""
    current_user.ai_data_consent = payload.ai_data_consent
    db.commit()
    db.refresh(current_user)
    return UserResponse(
        data=auth_service.to_user_public(current_user),
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.get(
    "",
    response_model=UsersListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("admin", "super_admin"))],
)
def list_users(
    request: Request,
    db: Session = Depends(get_db),
) -> UsersListResponse:
    """List user accounts for administrative management (server-side RBAC enforced)."""
    users = db.scalars(select(User).order_by(User.created_at.desc()).limit(100)).all()
    return UsersListResponse(
        data=[auth_service.to_user_public(u) for u in users],
        meta=MetaInfo(request_id=_req_id(request)),
    )


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def update_user_role(
    user_id: uuid.UUID,
    payload: AdminUserRoleUpdate,
    request: Request,
    actor: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update user role or active status (super_admin only)."""
    if user_id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Super administrators cannot modify their own role",
        )
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.role == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify another super administrator",
        )
    previous_role = target.role
    previous_active = target.is_active
    target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    admin_service.record_audit_log(
        db,
        actor=actor,
        action="user.role_updated",
        resource_type="user",
        resource_id=str(target.id),
        changes={
            "email": target.email,
            "previous_role": previous_role,
            "new_role": target.role,
            "previous_active": previous_active,
            "is_active": target.is_active,
        },
        client_ip=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(target)
    return UserResponse(
        data=auth_service.to_user_public(target),
        meta=MetaInfo(request_id=_req_id(request)),
    )
