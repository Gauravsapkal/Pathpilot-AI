import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class StudentNotification(Base):
    """Persistent in-app notifications with per-opportunity deduplication."""

    __tablename__ = "student_notifications"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "job_id",
            "notification_type",
            name="uq_student_notifications_dedup",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), index=True, nullable=True
    )
    notification_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="tpo_opportunity"
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    href: Mapped[str] = mapped_column(String(300), nullable=False, default="/jobs")
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class NotificationPreference(Base):
    """Per-student notification channel and opportunity delivery preferences."""

    __tablename__ = "notification_preferences"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    tpo_opportunities_in_app: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tpo_opportunities_email: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    include_jobs: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    include_internships: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    preferred_locations: Mapped[list[str]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
