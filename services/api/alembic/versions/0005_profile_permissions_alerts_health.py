"""user timezone, agent action permissions, permission audit, alerts, connection health

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # User profile: personal timezone
    op.add_column("users", sa.Column("timezone", sa.String(64), nullable=True))

    # Connection health ping
    op.add_column("connection_accounts", sa.Column("last_health_ping_ms", sa.Integer(), nullable=True))
    op.add_column("connection_accounts", sa.Column("last_health_checked_at", sa.DateTime(timezone=True)))
    op.add_column("connection_accounts", sa.Column("last_health_category", sa.String(32), nullable=True))

    # Agent action permissions (connection_id NULL => workspace default template, scope_key keeps UNIQUE portable)
    op.create_table(
        "agent_action_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "connection_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("connection_accounts.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("scope_key", sa.String(64), nullable=False, server_default="workspace_default"),
        sa.Column("action_key", sa.String(64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "updated_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", "scope_key", "action_key", name="uq_agent_action_permission_scope"),
    )
    op.create_index("ix_agent_action_permissions_workspace_id", "agent_action_permissions", ["workspace_id"])
    op.create_index("ix_agent_action_permissions_connection_id", "agent_action_permissions", ["connection_id"])

    op.create_table(
        "permission_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action_key", sa.String(64), nullable=False),
        sa.Column("old_value", sa.Boolean(), nullable=True),
        sa.Column("new_value", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_permission_audits_workspace_id", "permission_audits", ["workspace_id"])
    op.create_index("ix_permission_audits_connection_id", "permission_audits", ["connection_id"])

    op.create_table(
        "alerts",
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
            nullable=True,
        ),
        sa.Column("category", sa.String(48), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text()),
        sa.Column("href", sa.String(500)),
        sa.Column("fingerprint", sa.String(128), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True)),
        sa.Column("metadata", postgresql.JSONB()),
        sa.Column("qa_run_id", sa.String(120)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_alerts_workspace_id", "alerts", ["workspace_id"])
    op.create_index("ix_alerts_user_id", "alerts", ["user_id"])
    op.create_index("ix_alerts_category", "alerts", ["category"])
    op.create_index("ix_alerts_fingerprint", "alerts", ["fingerprint"])
    op.create_index("ix_alerts_qa_run_id", "alerts", ["qa_run_id"])
    op.create_index("ix_alerts_workspace_user_read", "alerts", ["workspace_id", "user_id", "read_at"])


def downgrade() -> None:
    op.drop_table("alerts")
    op.drop_table("permission_audits")
    op.drop_table("agent_action_permissions")
    op.drop_column("connection_accounts", "last_health_category")
    op.drop_column("connection_accounts", "last_health_checked_at")
    op.drop_column("connection_accounts", "last_health_ping_ms")
    op.drop_column("users", "timezone")
