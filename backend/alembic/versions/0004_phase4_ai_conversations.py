"""Phase 4 AI conversation history tables (ai_conversations, ai_messages).

Revision ID: 0004_phase4_ai_conversations
Revises: 0003_phase3_detection_ti
Create Date: 2026-12-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_phase4_ai_conversations"
down_revision: str | None = "0003_phase3_detection_ti"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False, server_default="SOC Assistant Session"),
        sa.Column("context_type", sa.String(length=40), nullable=False, server_default="general"),
        sa.Column("context_id", sa.String(length=64), nullable=True),
        sa.Column("model_name", sa.String(length=120), nullable=False, server_default="qwen2.5:1.5b"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_conversations_context_type", "ai_conversations", ["context_type"], unique=False)
    op.create_index("ix_ai_conversations_context_id", "ai_conversations", ["context_id"], unique=False)

    op.create_table(
        "ai_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("structured_response", sa.JSON(), nullable=True),
        sa.Column("observed_evidence", sa.JSON(), nullable=True),
        sa.Column("model_name", sa.String(length=120), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["ai_conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_messages_conversation_id", "ai_messages", ["conversation_id"], unique=False)
    op.create_index("ix_ai_messages_created_at", "ai_messages", ["created_at"], unique=False)
    op.create_index(
        "ix_ai_messages_conv_created",
        "ai_messages",
        ["conversation_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ai_messages_conv_created", table_name="ai_messages")
    op.drop_index("ix_ai_messages_created_at", table_name="ai_messages")
    op.drop_index("ix_ai_messages_conversation_id", table_name="ai_messages")
    op.drop_table("ai_messages")

    op.drop_index("ix_ai_conversations_context_id", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_context_type", table_name="ai_conversations")
    op.drop_table("ai_conversations")
