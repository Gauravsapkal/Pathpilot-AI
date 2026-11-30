import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.db.session import get_db
from app.models.auth import User
from app.schemas.health import MetaInfo
from app.schemas.notification import (
    NotificationInboxResponse,
    NotificationMarkResponse,
    NotificationPreferencePayload,
    NotificationPreferenceResponse,
)
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("", response_model=NotificationInboxResponse, status_code=status.HTTP_200_OK)
def get_my_notifications(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> NotificationInboxResponse:
    """List persistent in-app notifications for the authenticated user."""
    data = notification_service.list_student_notifications(db, current_user)
    return NotificationInboxResponse(data=data, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/{notification_id}/read",
    response_model=NotificationMarkResponse,
    status_code=status.HTTP_200_OK,
)
def mark_notification_read(
    notification_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> NotificationMarkResponse:
    """Mark one notification as read."""
    item = notification_service.mark_notification_read(db, current_user, notification_id)
    return NotificationMarkResponse(data=item, meta=MetaInfo(request_id=_req_id(request)))


@router.post("/read-all", response_model=NotificationInboxResponse, status_code=status.HTTP_200_OK)
def mark_all_notifications_read(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> NotificationInboxResponse:
    """Mark all unread notifications as read."""
    data = notification_service.mark_all_notifications_read(db, current_user)
    return NotificationInboxResponse(data=data, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    status_code=status.HTTP_200_OK,
)
def get_notification_preferences(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    """Fetch student notification preferences."""
    prefs = notification_service.get_or_default_preferences(db, current_user)
    return NotificationPreferenceResponse(data=prefs, meta=MetaInfo(request_id=_req_id(request)))


@router.put(
    "/preferences",
    response_model=NotificationPreferenceResponse,
    status_code=status.HTTP_200_OK,
)
def update_notification_preferences(
    payload: NotificationPreferencePayload,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    """Update student notification preferences."""
    prefs = notification_service.update_preferences(db, current_user, payload)
    return NotificationPreferenceResponse(data=prefs, meta=MetaInfo(request_id=_req_id(request)))
