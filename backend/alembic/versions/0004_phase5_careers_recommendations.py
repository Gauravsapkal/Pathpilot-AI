"""Phase 5 careers catalogue and recommendation tables.

Revision ID: 0004_phase5_careers_rec
Revises: 0003_phase4_assessments
Create Date: 2026-11-29 14:12:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_phase5_careers_rec"
down_revision: str | Sequence[str] | None = "0003_phase4_assessments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "careers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("responsibilities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("min_education_level", sa.String(length=40), nullable=False),
        sa.Column("experience_expectation", sa.String(length=150), nullable=False),
        sa.Column("interest_vector", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "related_career_slugs", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("learning_resources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("project_ideas", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("dataset_version", sa.String(length=30), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_careers")),
    )
    op.create_index(op.f("ix_careers_slug"), "careers", ["slug"], unique=True)

    op.create_table(
        "career_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("career_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requirement_type", sa.String(length=20), nullable=False),
        sa.Column("target_proficiency", sa.String(length=20), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(
            ["career_id"],
            ["careers.id"],
            name=op.f("fk_career_skills_career_id_careers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_career_skills_skill_id_skills"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_career_skills")),
        sa.UniqueConstraint("career_id", "skill_id", name="uq_career_skills_pair"),
    )
    op.create_index(
        op.f("ix_career_skills_career_id"), "career_skills", ["career_id"], unique=False
    )
    op.create_index(
        op.f("ix_career_skills_skill_id"), "career_skills", ["skill_id"], unique=False
    )

    op.create_table(
        "recommendation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("engine_type", sa.String(length=60), nullable=False),
        sa.Column("dataset_version", sa.String(length=30), nullable=False),
        sa.Column("weights_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["assessments.id"],
            name=op.f("fk_recommendation_runs_assessment_id_assessments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_recommendation_runs_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_runs")),
    )
    op.create_index(
        op.f("ix_recommendation_runs_user_id"), "recommendation_runs", ["user_id"], unique=False
    )

    op.create_table(
        "recommendation_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("career_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("total_score", sa.Float(), nullable=False),
        sa.Column("skill_score", sa.Float(), nullable=False),
        sa.Column("interest_score", sa.Float(), nullable=False),
        sa.Column("education_score", sa.Float(), nullable=False),
        sa.Column("matched_skills", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_skills", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("explanation", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["career_id"],
            ["careers.id"],
            name=op.f("fk_recommendation_items_career_id_careers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["recommendation_runs.id"],
            name=op.f("fk_recommendation_items_run_id_recommendation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_items")),
    )
    op.create_index(
        op.f("ix_recommendation_items_career_id"),
        "recommendation_items",
        ["career_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recommendation_items_run_id"), "recommendation_items", ["run_id"], unique=False
    )

    op.create_table(
        "recommendation_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("career_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("feedback_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["career_id"],
            ["careers.id"],
            name=op.f("fk_recommendation_feedback_career_id_careers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["recommendation_runs.id"],
            name=op.f("fk_recommendation_feedback_run_id_recommendation_runs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_recommendation_feedback_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_feedback")),
        sa.UniqueConstraint(
            "run_id", "user_id", "career_id", name="uq_recommendation_feedback_pair"
        ),
    )
    op.create_index(
        op.f("ix_recommendation_feedback_run_id"),
        "recommendation_feedback",
        ["run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recommendation_feedback_user_id"),
        "recommendation_feedback",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_recommendation_feedback_user_id"), table_name="recommendation_feedback")
    op.drop_index(op.f("ix_recommendation_feedback_run_id"), table_name="recommendation_feedback")
    op.drop_table("recommendation_feedback")
    op.drop_index(op.f("ix_recommendation_items_run_id"), table_name="recommendation_items")
    op.drop_index(op.f("ix_recommendation_items_career_id"), table_name="recommendation_items")
    op.drop_table("recommendation_items")
    op.drop_index(op.f("ix_recommendation_runs_user_id"), table_name="recommendation_runs")
    op.drop_table("recommendation_runs")
    op.drop_index(op.f("ix_career_skills_skill_id"), table_name="career_skills")
    op.drop_index(op.f("ix_career_skills_career_id"), table_name="career_skills")
    op.drop_table("career_skills")
    op.drop_index(op.f("ix_careers_slug"), table_name="careers")
    op.drop_table("careers")
