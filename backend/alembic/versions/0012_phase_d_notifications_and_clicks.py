"""Phase D add external apply clicks, student notifications, and notification preferences.

Revision ID: 0012_phase_d_notifications
Revises: 0011_phase_c_tpo_opportunities
Create Date: 2026-11-30 22:25:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0012_phase_d_notifications"
down_revision: str | Sequence[str] | None = "0011_phase_c_tpo_opportunities"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "external_apply_clicks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("clicked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_external_apply_clicks_user_id",
        "external_apply_clicks",
        ["user_id"],
    )
    op.create_index(
        "ix_external_apply_clicks_job_id",
        "external_apply_clicks",
        ["job_id"],
    )

    op.create_table(
        "student_notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("notification_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("href", sa.String(length=300), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "user_id",
            "job_id",
            "notification_type",
            name="uq_student_notifications_dedup",
        ),
    )
    op.create_index("ix_student_notifications_user_id", "student_notifications", ["user_id"])
    op.create_index("ix_student_notifications_job_id", "student_notifications", ["job_id"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "tpo_opportunities_in_app",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "tpo_opportunities_email",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("include_jobs", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "include_internships",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "preferred_locations",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("notification_preferences")
    op.drop_index("ix_student_notifications_job_id", table_name="student_notifications")
    op.drop_index("ix_student_notifications_user_id", table_name="student_notifications")
    op.drop_table("student_notifications")
    op.drop_index("ix_external_apply_clicks_job_id", table_name="external_apply_clicks")
    op.drop_index("ix_external_apply_clicks_user_id", table_name="external_apply_clicks")
    op.drop_table("external_apply_clicks")
