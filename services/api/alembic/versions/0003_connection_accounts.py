"""connection accounts

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "connection_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider_key", sa.String(32), nullable=False),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("account_ref", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="disconnected"),
        sa.Column("capabilities", postgresql.JSONB()),
        sa.Column("last_verified_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("qa_run_id", sa.String(120)),
        sa.Column("encrypted_token_ref", sa.String(255)),
        sa.Column("metadata", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", "provider_key", "account_ref", name="uq_connection_account"),
    )
    op.create_index("ix_connection_accounts_workspace_id", "connection_accounts", ["workspace_id"])
    op.create_index("ix_connection_accounts_provider_key", "connection_accounts", ["provider_key"])


def downgrade() -> None:
    op.drop_table("connection_accounts")
