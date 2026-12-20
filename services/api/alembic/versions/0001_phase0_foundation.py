"""phase0 foundation

Revision ID: 0001
Revises:
Create Date: 2026-12-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("locale", sa.String(16), server_default="en"),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("timezone", sa.String(64), server_default="Europe/Brussels"),
        sa.Column("is_demo", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"], unique=True)

    op.create_table(
        "memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_membership_workspace_user"),
    )
    op.create_index("ix_memberships_workspace_id", "memberships", ["workspace_id"])
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])

    op.create_table(
        "session_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_session_tokens_token_hash", "session_tokens", ["token_hash"], unique=True)
    op.create_index("ix_session_tokens_user_id", "session_tokens", ["user_id"])

    op.create_table(
        "creator_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE")),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("brand_name", sa.String(200), nullable=False),
        sa.Column("niche", sa.String(200)),
        sa.Column("goals", sa.Text()),
        sa.Column("tone", sa.String(120)),
        sa.Column("formality", sa.String(64)),
        sa.Column("language", sa.String(16), server_default="en"),
        sa.Column("allowed_topics", postgresql.JSONB()),
        sa.Column("style_notes", sa.Text()),
        sa.Column("approval_required", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", "version", name="uq_creator_profile_version"),
    )
    op.create_index("ix_creator_profiles_workspace_id", "creator_profiles", ["workspace_id"])

    op.create_table(
        "vocabulary_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE")),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("forbidden_words", postgresql.JSONB()),
        sa.Column("replacements", postgresql.JSONB()),
        sa.Column("preferred_vocabulary", postgresql.JSONB()),
        sa.Column("emoji_policy", sa.String(64)),
        sa.Column("hashtag_policy", sa.String(64)),
        sa.Column("platform_overrides", postgresql.JSONB()),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", "version", name="uq_vocab_rule_version"),
    )
    op.create_index("ix_vocabulary_rules_workspace_id", "vocabulary_rules", ["workspace_id"])

    op.create_table(
        "agent_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_key", sa.String(64), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("department", sa.String(80), nullable=False),
        sa.Column("role_description", sa.Text(), nullable=False),
        sa.Column("system_instruction", sa.Text(), nullable=False),
        sa.Column("version", sa.String(32), server_default="1.0.0"),
        sa.Column("allowed_tools", postgresql.JSONB()),
        sa.Column("input_schema", postgresql.JSONB()),
        sa.Column("output_schema", postgresql.JSONB()),
        sa.Column("model_profile", sa.String(64), server_default="default"),
        sa.Column("supervisor_key", sa.String(64)),
        sa.Column("requires_review", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("max_iterations", sa.Integer(), server_default="3"),
        sa.Column("timeout_seconds", sa.Integer(), server_default="120"),
        sa.Column("budget_tokens", sa.Integer(), server_default="50000"),
        sa.Column("sort_order", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("agent_key", name="uq_agent_key"),
    )
    op.create_index("ix_agent_definitions_agent_key", "agent_definitions", ["agent_key"])

    op.create_table(
        "agent_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE")),
        sa.Column("agent_key", sa.String(64), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("status", sa.String(64), nullable=False),
        sa.Column("runtime_status", sa.String(32), nullable=False),
        sa.Column("payload", postgresql.JSONB()),
        sa.Column("result_summary", sa.Text()),
        sa.Column("error_summary", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_tasks_workspace_id", "agent_tasks", ["workspace_id"])
    op.create_index("ix_agent_tasks_agent_key", "agent_tasks", ["agent_key"])

    op.create_table(
        "metric_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE")),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("account_ref", sa.String(128), nullable=False),
        sa.Column("metric_name", sa.String(64), nullable=False),
        sa.Column("metric_unit", sa.String(32), server_default="count"),
        sa.Column("value", sa.Numeric(18, 4), nullable=False),
        sa.Column("interval_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interval_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("is_demo", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("data_source", sa.String(64), server_default="fixture"),
        sa.Column("freshness_label", sa.String(32), server_default="demo"),
        sa.UniqueConstraint(
            "workspace_id",
            "provider",
            "account_ref",
            "metric_name",
            "interval_start",
            "interval_end",
            name="uq_metric_observation",
        ),
    )
    op.create_index("ix_metric_observations_workspace_id", "metric_observations", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("metric_observations")
    op.drop_table("agent_tasks")
    op.drop_table("agent_definitions")
    op.drop_table("vocabulary_rules")
    op.drop_table("creator_profiles")
    op.drop_table("session_tokens")
    op.drop_table("memberships")
    op.drop_table("workspaces")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS role_enum")
    op.execute("DROP TYPE IF EXISTS task_status_enum")
    op.execute("DROP TYPE IF EXISTS agent_runtime_status_enum")
