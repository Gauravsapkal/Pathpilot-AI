"""Add pro_report JSONB column to resume_analyses.

Revision ID: 0016_resume_pro_report
Revises: 0015_ai_conversation_archive
Create Date: 2026-12-15 15:48:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0016_resume_pro_report"
down_revision: str | Sequence[str] | None = "0015_ai_conversation_archive"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    op.add_column(
        "resume_analyses",
        sa.Column(
            "pro_report",
            json_type,
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("resume_analyses", "pro_report")
