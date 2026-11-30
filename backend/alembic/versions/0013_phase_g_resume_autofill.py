"""Phase G add structured resume autofill payload column to resume_analyses.

Revision ID: 0013_phase_g_resume_autofill
Revises: 0012_phase_d_notifications
Create Date: 2026-12-01 00:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0013_phase_g_resume_autofill"
down_revision: str | Sequence[str] | None = "0012_phase_d_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "resume_analyses",
        sa.Column(
            "autofill_data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("resume_analyses", "autofill_data")
