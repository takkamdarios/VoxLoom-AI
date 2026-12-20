"""war room collaboration fields

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("participant_agent_keys", postgresql.JSONB(), server_default="[]"))
    op.add_column("conversations", sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("conversations", sa.Column("archived_at", sa.DateTime(timezone=True)))
    op.add_column("conversations", sa.Column("status", sa.String(32), nullable=False, server_default="active"))
    op.add_column("conversations", sa.Column("last_message_preview", sa.String(280)))
    op.add_column("conversations", sa.Column("last_message_at", sa.DateTime(timezone=True)))
    op.add_column("conversations", sa.Column("qa_run_id", sa.String(120)))
    op.create_index("ix_conversations_qa_run_id", "conversations", ["qa_run_id"])

    op.create_table(
        "conversation_sequences",
        sa.Column(
            "conversation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("next_sequence", sa.Integer(), nullable=False, server_default="1"),
    )

    op.add_column("messages", sa.Column("author_display_name", sa.String(120)))
    op.add_column("messages", sa.Column("event_kind", sa.String(64)))
    op.add_column("messages", sa.Column("status", sa.String(32), nullable=False, server_default="delivered"))
    op.add_column("messages", sa.Column("client_message_id", sa.String(120)))
    op.add_column("messages", sa.Column("qa_run_id", sa.String(120)))
    op.create_index("ix_messages_qa_run_id", "messages", ["qa_run_id"])
    op.create_unique_constraint("uq_message_conversation_sequence", "messages", ["conversation_id", "sequence"])
    op.create_unique_constraint("uq_message_client_id", "messages", ["conversation_id", "client_message_id"])

    # Agent tasks: optional conversation + qa tagging
    op.add_column("agent_tasks", sa.Column("conversation_id", postgresql.UUID(as_uuid=True)))
    op.add_column("agent_tasks", sa.Column("qa_run_id", sa.String(120)))
    op.create_index("ix_agent_tasks_qa_run_id", "agent_tasks", ["qa_run_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_tasks_qa_run_id", table_name="agent_tasks")
    op.drop_column("agent_tasks", "qa_run_id")
    op.drop_column("agent_tasks", "conversation_id")
    op.drop_constraint("uq_message_client_id", "messages", type_="unique")
    op.drop_constraint("uq_message_conversation_sequence", "messages", type_="unique")
    op.drop_index("ix_messages_qa_run_id", table_name="messages")
    op.drop_column("messages", "qa_run_id")
    op.drop_column("messages", "client_message_id")
    op.drop_column("messages", "status")
    op.drop_column("messages", "event_kind")
    op.drop_column("messages", "author_display_name")
    op.drop_table("conversation_sequences")
    op.drop_index("ix_conversations_qa_run_id", table_name="conversations")
    op.drop_column("conversations", "qa_run_id")
    op.drop_column("conversations", "last_message_at")
    op.drop_column("conversations", "last_message_preview")
    op.drop_column("conversations", "status")
    op.drop_column("conversations", "archived_at")
    op.drop_column("conversations", "pinned")
    op.drop_column("conversations", "participant_agent_keys")
