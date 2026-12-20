"""Ayrshare multi-tenant profiles, link sessions, webhook events.

Revision ID: 0010
Revises: 0009
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

provisioning_enum = sa.Enum(
    "pending",
    "active",
    "failed",
    "orphaned",
    "offboarded",
    name="profile_provisioning_status_enum",
    native_enum=False,
)
link_session_enum = sa.Enum(
    "pending",
    "opened",
    "completed",
    "expired",
    "cancelled",
    "failed",
    name="link_session_status_enum",
    native_enum=False,
)


def upgrade() -> None:
    provisioning_enum.create(op.get_bind(), checkfirst=True)
    link_session_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "social_provider_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("external_ref_id", sa.String(128)),
        sa.Column("encrypted_profile_key", sa.Text()),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("provisioning_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("last_error", sa.Text()),
        sa.Column("webhook_secret_ciphertext", sa.Text()),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", name="uq_social_provider_profile_workspace"),
    )
    op.create_index("ix_social_provider_profiles_workspace_id", "social_provider_profiles", ["workspace_id"])
    op.create_index("ix_social_provider_profiles_external_ref_id", "social_provider_profiles", ["external_ref_id"])

    op.create_table(
        "social_link_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("initiated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column(
            "provider_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("social_provider_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("platform", sa.String(32), nullable=False),
        sa.Column("external_session_id", sa.String(128), nullable=False),
        sa.Column("link_mode", sa.String(32), nullable=False, server_default="grid"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("session_url", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "connection_account_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("connection_accounts.id", ondelete="SET NULL"),
        ),
        sa.Column("last_error", sa.Text()),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_social_link_sessions_workspace_id", "social_link_sessions", ["workspace_id"])
    op.create_index("ix_social_link_sessions_provider_profile_id", "social_link_sessions", ["provider_profile_id"])
    op.create_index("ix_social_link_sessions_platform", "social_link_sessions", ["platform"])
    op.create_index("ix_social_link_sessions_external_session_id", "social_link_sessions", ["external_session_id"])

    op.create_table(
        "ayrshare_webhook_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hook_id", sa.String(128), nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
        ),
        sa.Column(
            "provider_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("social_provider_profiles.id", ondelete="SET NULL"),
        ),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb")),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("hook_id", name="uq_ayrshare_webhook_hook_id"),
    )
    op.create_index("ix_ayrshare_webhook_events_hook_id", "ayrshare_webhook_events", ["hook_id"])
    op.create_index("ix_ayrshare_webhook_events_workspace_id", "ayrshare_webhook_events", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("ayrshare_webhook_events")
    op.drop_table("social_link_sessions")
    op.drop_table("social_provider_profiles")
    link_session_enum.drop(op.get_bind(), checkfirst=True)
    provisioning_enum.drop(op.get_bind(), checkfirst=True)
