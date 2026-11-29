import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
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


class Career(Base):
    """Curated career catalogue entry with skill, interest, and education metadata."""

    __tablename__ = "careers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="software")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    responsibilities: Mapped[list[str]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    min_education_level: Mapped[str] = mapped_column(
        String(40), nullable=False, default="undergraduate"
    )
    experience_expectation: Mapped[str] = mapped_column(
        String(150), nullable=False, default="Fresher / 0-1 years"
    )
    interest_vector: Mapped[dict[str, float]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    related_career_slugs: Mapped[list[str]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    learning_resources: Mapped[list[dict[str, str]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    project_ideas: Mapped[list[str]] = mapped_column(JSONVariant, nullable=False, default=list)
    dataset_version: Mapped[str] = mapped_column(String(30), nullable=False, default="v1.0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    skills = relationship(
        "CareerSkill", back_populates="career", cascade="all, delete-orphan"
    )


class CareerSkill(Base):
    """Required or preferred skill expectation for a career."""

    __tablename__ = "career_skills"
    __table_args__ = (UniqueConstraint("career_id", "skill_id", name="uq_career_skills_pair"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    career_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("careers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    requirement_type: Mapped[str] = mapped_column(String(20), nullable=False, default="required")
    target_proficiency: Mapped[str] = mapped_column(
        String(20), nullable=False, default="intermediate"
    )
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)

    career = relationship("Career", back_populates="skills")
    skill = relationship("Skill")


class RecommendationRun(Base):
    """Persisted deterministic recommendation snapshot for a student."""

    __tablename__ = "recommendation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="SET NULL"),
        nullable=True,
    )
    engine_type: Mapped[str] = mapped_column(
        String(60), nullable=False, default="deterministic_weighted_v1"
    )
    dataset_version: Mapped[str] = mapped_column(String(30), nullable=False, default="v1.0")
    weights_config: Mapped[dict[str, float]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    items = relationship(
        "RecommendationItem",
        back_populates="run",
        order_by="RecommendationItem.rank",
        cascade="all, delete-orphan",
    )


class RecommendationItem(Base):
    """Ranked career recommendation item with explainable factor scores."""

    __tablename__ = "recommendation_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("recommendation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    career_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("careers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    skill_score: Mapped[float] = mapped_column(Float, nullable=False)
    interest_score: Mapped[float] = mapped_column(Float, nullable=False)
    education_score: Mapped[float] = mapped_column(Float, nullable=False)
    matched_skills: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    missing_skills: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    explanation: Mapped[list[str]] = mapped_column(JSONVariant, nullable=False, default=list)

    run = relationship("RecommendationRun", back_populates="items")
    career = relationship("Career")


class RecommendationFeedback(Base):
    """Student feedback on a generated career recommendation."""

    __tablename__ = "recommendation_feedback"
    __table_args__ = (
        UniqueConstraint("run_id", "user_id", "career_id", name="uq_recommendation_feedback_pair"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("recommendation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    career_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("careers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    feedback_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
