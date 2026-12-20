from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.types import GUID, JSONType


class AgentRuntimeStatus(str, enum.Enum):
    idle = "idle"
    running = "running"
    paused = "paused"
    waiting = "waiting"
    error = "error"
    disabled = "disabled"


class TaskStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    waiting_for_dependency = "waiting_for_dependency"
    waiting_for_human = "waiting_for_human"
    needs_revision = "needs_revision"
    blocked = "blocked"
    failed = "failed"
    cancelled = "cancelled"
    approved = "approved"
    scheduled = "scheduled"
    executing = "executing"
    succeeded = "succeeded"
    uncertain = "uncertain"
    reconciled = "reconciled"


class AgentDefinition(Base):
    __tablename__ = "agent_definitions"
    __table_args__ = (UniqueConstraint("agent_key", name="uq_agent_key"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    agent_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    role_description: Mapped[str] = mapped_column(Text, nullable=False)
    system_instruction: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    allowed_tools: Mapped[list] = mapped_column(JSONType, default=list)
    input_schema: Mapped[dict] = mapped_column(JSONType, default=dict)
    output_schema: Mapped[dict] = mapped_column(JSONType, default=dict)
    model_profile: Mapped[str] = mapped_column(String(64), default="default")
    supervisor_key: Mapped[str | None] = mapped_column(String(64))
    requires_review: Mapped[bool] = mapped_column(Boolean, default=True)
    max_iterations: Mapped[int] = mapped_column(Integer, default=3)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=120)
    budget_tokens: Mapped[int] = mapped_column(Integer, default=50_000)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AgentTask(Base):
    __tablename__ = "agent_tasks"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), index=True)
    agent_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus, name="task_status_enum", native_enum=False), default=TaskStatus.queued
    )
    runtime_status: Mapped[AgentRuntimeStatus] = mapped_column(
        Enum(AgentRuntimeStatus, name="agent_runtime_status_enum", native_enum=False),
        default=AgentRuntimeStatus.idle,
    )
    payload: Mapped[dict] = mapped_column(JSONType, default=dict)
    result_summary: Mapped[str | None] = mapped_column(Text)
    error_summary: Mapped[str | None] = mapped_column(Text)
    qa_run_id: Mapped[str | None] = mapped_column(String(120), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
