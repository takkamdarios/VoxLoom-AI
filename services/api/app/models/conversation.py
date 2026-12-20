from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.types import GUID, JSONType


class ConversationKind(str, enum.Enum):
    war_room = "war_room"
    agent_dm = "agent_dm"
    project = "project"
    archived = "archived"


class MessageAuthorType(str, enum.Enum):
    human = "human"
    agent = "agent"
    system = "system"


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[ConversationKind] = mapped_column(
        Enum(ConversationKind, name="conversation_kind_enum", native_enum=False),
        default=ConversationKind.war_room,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    project_key: Mapped[str | None] = mapped_column(String(120))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL")
    )
    participant_agent_keys: Mapped[list] = mapped_column(JSONType, default=list)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    last_message_preview: Mapped[str | None] = mapped_column(String(280))
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    qa_run_id: Mapped[str | None] = mapped_column(String(120), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ConversationSequence(Base):
    """Per-room sequence allocator — concurrency-safe alternative to max(sequence)+1."""

    __tablename__ = "conversation_sequences"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True
    )
    next_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("conversation_id", "sequence", name="uq_message_conversation_sequence"),
        UniqueConstraint("conversation_id", "client_message_id", name="uq_message_client_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    author_type: Mapped[MessageAuthorType] = mapped_column(
        Enum(MessageAuthorType, name="message_author_type_enum", native_enum=False),
        nullable=False,
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"))
    author_agent_key: Mapped[str | None] = mapped_column(String(64))
    author_display_name: Mapped[str | None] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    mentions: Mapped[list] = mapped_column(JSONType, default=list)
    task_event: Mapped[dict | None] = mapped_column(JSONType)
    event_kind: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="delivered", nullable=False)
    client_message_id: Mapped[str | None] = mapped_column(String(120))
    qa_run_id: Mapped[str | None] = mapped_column(String(120), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
