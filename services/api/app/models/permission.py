from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.types import GUID

# Every grantable agent action. There are deliberately NO delete_* actions: agents may never delete
# posts, comments or messages, and the API rejects any such key.
ACTION_KEYS: tuple[str, ...] = (
    "read_posts",
    "read_comments",
    "read_messages",
    "view_analytics",
    "access_account_details",
    "create_drafts",
    "create_posts",
    "edit_drafts",
    "edit_published_posts",
    "schedule_posts",
    "publish_approved_posts",
    "create_comments",
    "edit_own_comments",
    "reply_to_comments",
    "draft_replies",
    "respond_to_messages",
    "generate_edit_media",
    "sync_insights",
    "create_reports",
)

# Documented for API consumers; these are always denied and can never be stored.
FORBIDDEN_ACTION_KEYS: tuple[str, ...] = ("delete_post", "delete_comment", "delete_message")

# `scope_key` value for the workspace-default template (connection_id IS NULL). A real string keeps
# the uniqueness constraint portable (SQLite and PostgreSQL both treat NULLs as distinct in UNIQUE).
WORKSPACE_DEFAULT_SCOPE = "workspace_default"


def is_delete_action(action_key: str) -> bool:
    return "delete" in action_key.strip().lower()


def scope_key_for(connection_id: uuid.UUID | None) -> str:
    return WORKSPACE_DEFAULT_SCOPE if connection_id is None else str(connection_id)


class AgentActionPermission(Base):
    __tablename__ = "agent_action_permissions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "scope_key", "action_key", name="uq_agent_action_permission_scope"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # NULL => workspace default template.
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("connection_accounts.id", ondelete="CASCADE"), index=True, nullable=True
    )
    scope_key: Mapped[str] = mapped_column(String(64), nullable=False, default=WORKSPACE_DEFAULT_SCOPE)
    action_key: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PermissionAudit(Base):
    __tablename__ = "permission_audits"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action_key: Mapped[str] = mapped_column(String(64), nullable=False)
    old_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    new_value: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
