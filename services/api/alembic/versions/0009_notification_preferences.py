"""Notification channel preferences (WhatsApp phone opt-in, email, in-app).

Revision ID: 0009
Revises: 0008
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

notification_channel_enum = sa.Enum(
    "whatsapp",
    "email",
    "in_app",
    name="notification_channel_enum",
    native_enum=False,
)


def upgrade() -> None:
    notification_channel_enum.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "notification_channel_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", notification_channel_enum, nullable=False),
        sa.Column("destination", sa.String(32), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preferences", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("workspace_id", "user_id", "channel", name="uq_notification_pref_channel"),
    )
    op.create_index(
        "ix_notification_channel_preferences_workspace_id",
        "notification_channel_preferences",
        ["workspace_id"],
    )
    op.create_index(
        "ix_notification_channel_preferences_user_id",
        "notification_channel_preferences",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_table("notification_channel_preferences")
    notification_channel_enum.drop(op.get_bind(), checkfirst=True)