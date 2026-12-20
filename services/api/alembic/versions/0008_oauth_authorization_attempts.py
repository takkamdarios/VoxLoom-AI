"""OAuth authorization attempts (one-time state, lifecycle, result codes).

Supersedes the ``oauth_states`` table for new flows; the old table is left in place (no data loss).

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "oauth_authorization_attempts",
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
        sa.Column("provider_key", sa.String(32), nullable=False),
        sa.Column(
            "requested_capabilities",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("credential_config_version", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(128), nullable=False, unique=True),
        sa.Column("code_verifier", sa.String(128), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("result_code", sa.String(64), nullable=True),
        sa.Column(
            "connection_account_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("connection_accounts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'consumed', 'expired', 'failed', 'cancelled')",
            name="ck_oauth_attempt_status",
        ),
    )
    op.create_index(
        "ix_oauth_authorization_attempts_workspace_id", "oauth_authorization_attempts", ["workspace_id"]
    )
    op.create_index("ix_oauth_authorization_attempts_expires_at", "oauth_authorization_attempts", ["expires_at"])
    op.create_index(
        "ix_oauth_authorization_attempts_ws_provider_status",
        "oauth_authorization_attempts",
        ["workspace_id", "provider_key", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_oauth_authorization_attempts_ws_provider_status", table_name="oauth_authorization_attempts")
    op.drop_index("ix_oauth_authorization_attempts_expires_at", table_name="oauth_authorization_attempts")
    op.drop_index("ix_oauth_authorization_attempts_workspace_id", table_name="oauth_authorization_attempts")
    op.drop_table("oauth_authorization_attempts")
