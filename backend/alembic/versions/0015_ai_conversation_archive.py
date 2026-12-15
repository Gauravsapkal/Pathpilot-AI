"""Add is_archived support to ai_conversations.

Revision ID: 0015_ai_conversation_archive
Revises: 0014_batch1_batch3_upgrade
Create Date: 2026-12-15 15:32:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_ai_conversation_archive"
down_revision: str | Sequence[str] | None = "0014_batch1_batch3_upgrade"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ai_conversations",
        sa.Column(
            "is_archived",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_index(
        "ix_ai_conversations_user_archived",
        "ai_conversations",
        ["user_id", "is_archived"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ai_conversations_user_archived", table_name="ai_conversations")
    op.drop_column("ai_conversations", "is_archived")
