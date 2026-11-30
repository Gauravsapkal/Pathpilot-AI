"""Phase C extend jobs table for TPO placement opportunities.

Revision ID: 0011_phase_c_tpo_opportunities
Revises: 0010_phase_b_tpo_auth
Create Date: 2026-11-30 21:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0011_phase_c_tpo_opportunities"
down_revision: str | Sequence[str] | None = "0010_phase_b_tpo_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column("tpo_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "jobs",
        sa.Column(
            "opportunity_status",
            sa.String(length=20),
            server_default="published",
            nullable=False,
        ),
    )
    op.add_column(
        "jobs",
        sa.Column(
            "opportunity_type",
            sa.String(length=30),
            server_default="full_time",
            nullable=False,
        ),
    )
    op.add_column("jobs", sa.Column("company_logo_url", sa.String(length=500), nullable=True))
    op.add_column("jobs", sa.Column("responsibilities", sa.Text(), nullable=True))
    op.add_column(
        "jobs",
        sa.Column(
            "preferred_skills",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )
    op.add_column(
        "jobs",
        sa.Column(
            "eligibility_criteria",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column("jobs", sa.Column("compensation_label", sa.String(length=120), nullable=True))
    op.add_column(
        "jobs",
        sa.Column("application_open_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("jobs", sa.Column("contact_info", sa.Text(), nullable=True))
    op.add_column("jobs", sa.Column("additional_instructions", sa.Text(), nullable=True))
    op.add_column(
        "jobs",
        sa.Column(
            "external_apply_clicks",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column("jobs", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))

    op.create_foreign_key(
        "fk_jobs_tpo_profile_id_tpo_profiles",
        "jobs",
        "tpo_profiles",
        ["tpo_profile_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_jobs_tpo_profile_id", "jobs", ["tpo_profile_id"], unique=False)
    op.create_index("ix_jobs_opportunity_status", "jobs", ["opportunity_status"], unique=False)
    op.create_index("ix_jobs_opportunity_type", "jobs", ["opportunity_type"], unique=False)
    op.create_index("ix_jobs_published_at", "jobs", ["published_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_jobs_published_at", table_name="jobs")
    op.drop_index("ix_jobs_opportunity_type", table_name="jobs")
    op.drop_index("ix_jobs_opportunity_status", table_name="jobs")
    op.drop_index("ix_jobs_tpo_profile_id", table_name="jobs")
    op.drop_constraint("fk_jobs_tpo_profile_id_tpo_profiles", "jobs", type_="foreignkey")
    op.drop_column("jobs", "published_at")
    op.drop_column("jobs", "external_apply_clicks")
    op.drop_column("jobs", "additional_instructions")
    op.drop_column("jobs", "contact_info")
    op.drop_column("jobs", "application_open_at")
    op.drop_column("jobs", "compensation_label")
    op.drop_column("jobs", "eligibility_criteria")
    op.drop_column("jobs", "preferred_skills")
    op.drop_column("jobs", "responsibilities")
    op.drop_column("jobs", "company_logo_url")
    op.drop_column("jobs", "opportunity_type")
    op.drop_column("jobs", "opportunity_status")
    op.drop_column("jobs", "tpo_profile_id")
