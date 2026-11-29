"""Phase 6 skill gaps, learning resources, roadmaps, and progress logs.

Revision ID: 0005_phase6_skill_gaps_roadmaps
Revises: 0004_phase5_careers_rec
Create Date: 2026-11-29 14:35:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_phase6_skill_gaps_roadmaps"
down_revision: str | Sequence[str] | None = "0004_phase5_careers_rec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "learning_resources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("provider", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=40), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("difficulty", sa.String(length=30), nullable=False),
        sa.Column("is_free", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_learning_resources_skill_id_skills"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_learning_resources")),
    )
    op.create_index(
        op.f("ix_learning_resources_skill_id"), "learning_resources", ["skill_id"], unique=False
    )

    op.create_table(
        "roadmaps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("career_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("weekly_hours", sa.Integer(), nullable=False),
        sa.Column("completion_pct", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["career_id"],
            ["careers.id"],
            name=op.f("fk_roadmaps_career_id_careers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_roadmaps_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roadmaps")),
    )
    op.create_index(op.f("ix_roadmaps_career_id"), "roadmaps", ["career_id"], unique=False)
    op.create_index(op.f("ix_roadmaps_user_id"), "roadmaps", ["user_id"], unique=False)

    op.create_table(
        "roadmap_milestones",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("roadmap_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("skills_covered", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("estimated_hours", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["roadmap_id"],
            ["roadmaps.id"],
            name=op.f("fk_roadmap_milestones_roadmap_id_roadmaps"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roadmap_milestones")),
    )
    op.create_index(
        op.f("ix_roadmap_milestones_roadmap_id"),
        "roadmap_milestones",
        ["roadmap_id"],
        unique=False,
    )

    op.create_table(
        "roadmap_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("milestone_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("task_type", sa.String(length=20), nullable=False),
        sa.Column("resource_urls", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_completed", sa.Boolean(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["milestone_id"],
            ["roadmap_milestones.id"],
            name=op.f("fk_roadmap_tasks_milestone_id_roadmap_milestones"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roadmap_tasks")),
    )
    op.create_index(
        op.f("ix_roadmap_tasks_milestone_id"), "roadmap_tasks", ["milestone_id"], unique=False
    )

    op.create_table(
        "skill_progress_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_proficiency", sa.String(length=20), nullable=True),
        sa.Column("new_proficiency", sa.String(length=20), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_skill_progress_logs_skill_id_skills"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_skill_progress_logs_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skill_progress_logs")),
    )
    op.create_index(
        op.f("ix_skill_progress_logs_skill_id"),
        "skill_progress_logs",
        ["skill_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_skill_progress_logs_user_id"), "skill_progress_logs", ["user_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_skill_progress_logs_user_id"), table_name="skill_progress_logs")
    op.drop_index(op.f("ix_skill_progress_logs_skill_id"), table_name="skill_progress_logs")
    op.drop_table("skill_progress_logs")
    op.drop_index(op.f("ix_roadmap_tasks_milestone_id"), table_name="roadmap_tasks")
    op.drop_table("roadmap_tasks")
    op.drop_index(op.f("ix_roadmap_milestones_roadmap_id"), table_name="roadmap_milestones")
    op.drop_table("roadmap_milestones")
    op.drop_index(op.f("ix_roadmaps_user_id"), table_name="roadmaps")
    op.drop_index(op.f("ix_roadmaps_career_id"), table_name="roadmaps")
    op.drop_table("roadmaps")
    op.drop_index(op.f("ix_learning_resources_skill_id"), table_name="learning_resources")
    op.drop_table("learning_resources")
