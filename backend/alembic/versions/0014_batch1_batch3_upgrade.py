"""Batch 1 & Batch 3 upgrade: campus apply, rounds, portfolio, quizzes, OAuth.

Revision ID: 0014_batch1_batch3_upgrade
Revises: 0013_phase_g_resume_autofill
Create Date: 2026-12-15 10:25:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0014_batch1_batch3_upgrade"
down_revision: str | Sequence[str] | None = "0013_phase_g_resume_autofill"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Jobs: allow TPO portal applications
    op.add_column(
        "jobs",
        sa.Column(
            "accept_portal_applications",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    # Campus applications (Batch 1A)
    op.create_table(
        "campus_applications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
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
        sa.Column(
            "resume_analysis_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("resume_analyses.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("cover_note", sa.Text(), nullable=True),
        sa.Column(
            "profile_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="applied"),
        sa.Column("tpo_notes", sa.Text(), nullable=True),
        sa.Column(
            "applied_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("user_id", "job_id", name="uq_campus_applications_user_job"),
    )
    op.create_index("ix_campus_applications_user_id", "campus_applications", ["user_id"])
    op.create_index("ix_campus_applications_job_id", "campus_applications", ["job_id"])
    op.create_index("ix_campus_applications_status", "campus_applications", ["status"])

    # Placement rounds (Batch 1B / 1C)
    op.create_table(
        "placement_rounds",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "job_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("round_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("round_type", sa.String(length=40), nullable=False, server_default="ppt"),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("venue", sa.String(length=240), nullable=True),
        sa.Column("meeting_link", sa.String(length=500), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_placement_rounds_job_id", "placement_rounds", ["job_id"])

    # Skill verification quizzes (Batch 3B)
    op.create_table(
        "skill_quizzes",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "skill_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("skills.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("time_limit_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("pass_threshold_pct", sa.Integer(), nullable=False, server_default="70"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_skill_quizzes_skill_id", "skill_quizzes", ["skill_id"])

    op.create_table(
        "skill_quiz_questions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "quiz_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("skill_quizzes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("correct_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("difficulty", sa.String(length=30), nullable=False, server_default="beginner"),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_skill_quiz_questions_quiz_id", "skill_quiz_questions", ["quiz_id"])

    op.create_table(
        "skill_quiz_attempts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "quiz_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("skill_quizzes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("score_pct", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_questions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "answers",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_skill_quiz_attempts_user_id", "skill_quiz_attempts", ["user_id"])
    op.create_index("ix_skill_quiz_attempts_quiz_id", "skill_quiz_attempts", ["quiz_id"])

    # Student profile portfolio slug (Batch 3A) & verified skills (Batch 3B)
    op.add_column(
        "student_profiles",
        sa.Column("portfolio_slug", sa.String(length=100), nullable=True),
    )
    op.create_index(
        "ix_student_profiles_portfolio_slug",
        "student_profiles",
        ["portfolio_slug"],
        unique=True,
    )

    op.add_column(
        "student_skills",
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "student_skills",
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "student_skills",
        sa.Column(
            "verification_quiz_attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("skill_quiz_attempts.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "student_skills",
        sa.Column(
            "is_portfolio_visible",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )

    # OAuth connections (Batch 3D)
    op.create_table(
        "oauth_connections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("provider_user_id", sa.String(length=200), nullable=False),
        sa.Column("provider_username", sa.String(length=150), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
        sa.Column("access_token_encrypted", sa.Text(), nullable=True),
        sa.Column("refresh_token_encrypted", sa.Text(), nullable=True),
        sa.Column(
            "connected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("provider", "provider_user_id", name="uq_oauth_provider_user"),
        sa.UniqueConstraint("user_id", "provider", name="uq_oauth_user_provider"),
    )
    op.create_index("ix_oauth_connections_user_id", "oauth_connections", ["user_id"])
    op.create_index("ix_oauth_connections_provider", "oauth_connections", ["provider"])


def downgrade() -> None:
    op.drop_index("ix_oauth_connections_provider", table_name="oauth_connections")
    op.drop_index("ix_oauth_connections_user_id", table_name="oauth_connections")
    op.drop_table("oauth_connections")

    op.drop_column("student_skills", "is_portfolio_visible")
    op.drop_column("student_skills", "verification_quiz_attempt_id")
    op.drop_column("student_skills", "verified_at")
    op.drop_column("student_skills", "is_verified")

    op.drop_index("ix_student_profiles_portfolio_slug", table_name="student_profiles")
    op.drop_column("student_profiles", "portfolio_slug")

    op.drop_index("ix_skill_quiz_attempts_quiz_id", table_name="skill_quiz_attempts")
    op.drop_index("ix_skill_quiz_attempts_user_id", table_name="skill_quiz_attempts")
    op.drop_table("skill_quiz_attempts")

    op.drop_index("ix_skill_quiz_questions_quiz_id", table_name="skill_quiz_questions")
    op.drop_table("skill_quiz_questions")

    op.drop_index("ix_skill_quizzes_skill_id", table_name="skill_quizzes")
    op.drop_table("skill_quizzes")

    op.drop_index("ix_placement_rounds_job_id", table_name="placement_rounds")
    op.drop_table("placement_rounds")

    op.drop_index("ix_campus_applications_status", table_name="campus_applications")
    op.drop_index("ix_campus_applications_job_id", table_name="campus_applications")
    op.drop_index("ix_campus_applications_user_id", table_name="campus_applications")
    op.drop_table("campus_applications")

    op.drop_column("jobs", "accept_portal_applications")
