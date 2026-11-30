"""Phase B TPO role profile and admin approval table.

Revision ID: 0010_phase_b_tpo_auth
Revises: 0009_phase10_audit_logs
Create Date: 2026-11-30 19:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010_phase_b_tpo_auth"
down_revision: str | Sequence[str] | None = "0009_phase10_audit_logs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tpo_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("official_email", sa.String(length=320), nullable=False),
        sa.Column("institution_name", sa.String(length=220), nullable=False),
        sa.Column("department", sa.String(length=150), nullable=False),
        sa.Column("designation", sa.String(length=120), nullable=False),
        sa.Column("contact_number", sa.String(length=30), nullable=False),
        sa.Column("approval_status", sa.String(length=20), nullable=False),
        sa.Column("approved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(
        "ix_tpo_profiles_approval_status",
        "tpo_profiles",
        ["approval_status"],
        unique=False,
    )
    op.create_index(
        "ix_tpo_profiles_institution_name",
        "tpo_profiles",
        ["institution_name"],
        unique=False,
    )
    op.create_index(
        "ix_tpo_profiles_official_email",
        "tpo_profiles",
        ["official_email"],
        unique=False,
    )
    op.create_index(
        "ix_tpo_profiles_user_id",
        "tpo_profiles",
        ["user_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_tpo_profiles_user_id", table_name="tpo_profiles")
    op.drop_index("ix_tpo_profiles_official_email", table_name="tpo_profiles")
    op.drop_index("ix_tpo_profiles_institution_name", table_name="tpo_profiles")
    op.drop_index("ix_tpo_profiles_approval_status", table_name="tpo_profiles")
    op.drop_table("tpo_profiles")
