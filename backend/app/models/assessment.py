import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AssessmentQuestion(Base):
    """Configurable question bank entry supporting single choice, multi-select, and ratings."""

    __tablename__ = "assessment_questions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(30), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    min_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_selections: Mapped[int | None] = mapped_column(Integer, nullable=True)
    domain_weights: Mapped[dict[str, float]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    options = relationship(
        "AssessmentOption",
        back_populates="question",
        order_by="AssessmentOption.display_order",
        cascade="all, delete-orphan",
    )


class AssessmentOption(Base):
    """Selectable option for single_choice and multi_select questions."""

    __tablename__ = "assessment_options"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(240), nullable=False)
    value: Mapped[str] = mapped_column(String(100), nullable=False)
    score_vector: Mapped[dict[str, float]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    question = relationship("AssessmentQuestion", back_populates="options")


class Assessment(Base):
    """Student assessment session supporting save-and-resume and submission."""

    __tablename__ = "assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="in_progress")
    current_step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    responses = relationship(
        "AssessmentResponse", back_populates="assessment", cascade="all, delete-orphan"
    )
    result = relationship(
        "AssessmentResult",
        back_populates="assessment",
        uselist=False,
        cascade="all, delete-orphan",
    )


class AssessmentResponse(Base):
    """Persisted answer per question within a student's assessment."""

    __tablename__ = "assessment_responses"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_assessment_response_pair"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    selected_option_ids: Mapped[list[str]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    rating_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    assessment = relationship("Assessment", back_populates="responses")
    question = relationship("AssessmentQuestion")


class AssessmentResult(Base):
    """Deterministic scoring snapshot generated on assessment submission."""

    __tablename__ = "assessment_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    domain_scores: Mapped[dict[str, float]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    top_domains: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    learning_profile: Mapped[dict[str, str]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    scoring_version: Mapped[str] = mapped_column(String(30), nullable=False, default="v1.0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    assessment = relationship("Assessment", back_populates="result")
