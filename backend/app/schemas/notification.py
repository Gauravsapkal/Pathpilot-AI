import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.health import MetaInfo


class StudentNotificationRead(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID | None = None
    notification_type: str
    title: str
    message: str
    href: str
    is_read: bool
    created_at: datetime


class NotificationInboxData(BaseModel):
    items: list[StudentNotificationRead]
    unread_count: int


class NotificationInboxResponse(BaseModel):
    data: NotificationInboxData
    meta: MetaInfo


class NotificationMarkResponse(BaseModel):
    data: StudentNotificationRead
    meta: MetaInfo


class NotificationPreferencePayload(BaseModel):
    tpo_opportunities_in_app: bool = True
    tpo_opportunities_email: bool = True
    include_jobs: bool = True
    include_internships: bool = True
    preferred_locations: list[str] = Field(default_factory=list, max_length=10)


class NotificationPreferenceResponse(BaseModel):
    data: NotificationPreferencePayload
    meta: MetaInfo
