"""LoomCircle collaboration helpers — sequence allocation, mention validation, simulation fallback.

Real agent execution lives in `app.services.agent_runtime`; the deterministic ack builders here are only
used when AGENT_RUNTIME_MODE=simulation (explicitly labelled TEST SIMULATION).
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent import AgentDefinition, AgentRuntimeStatus, AgentTask, TaskStatus
from app.models.conversation import Conversation, ConversationSequence, Message, MessageAuthorType

# Mentions must be @agent at a token boundary — not the local-part of an email (jo@radar.com).
MENTION_RE = re.compile(r"(?<![A-Za-z0-9._-])@([A-Za-z][A-Za-z0-9_-]{1,63})\b")


def extract_mentions(body: str) -> list[str]:
    """Return deduplicated lowercase mention keys in first-seen order.

    Skips @handles that are clearly email local-parts (char before @ is word-ish)
    and addresses where `@name` is immediately followed by a domain dot+tld pattern
    without whitespace (e.g. user@radar.com).
    """
    seen: set[str] = set()
    ordered: list[str] = []
    for m in MENTION_RE.finditer(body):
        # Reject email-like: @name.tld with no space after the name
        after = body[m.end() : m.end() + 64]
        if after.startswith(".") and re.match(r"\.[A-Za-z]{2,}", after):
            continue
        key = m.group(1).lower()
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def allocate_sequences(db: Session, conversation_id: uuid.UUID, count: int = 1) -> list[int]:
    """Atomically allocate `count` sequence numbers for a conversation.

    Uses a dedicated allocator row with SELECT FOR UPDATE when the dialect supports it;
    falls back to a locked upsert pattern for SQLite test runs.
    """
    if count < 1:
        raise ValueError("count must be >= 1")

    row = db.get(ConversationSequence, conversation_id)
    if row is None:
        row = ConversationSequence(conversation_id=conversation_id, next_sequence=1)
        db.add(row)
        db.flush()

    # Dialect-aware lock: Postgres supports FOR UPDATE; SQLite ignores it safely in-process.
    locked = (
        db.execute(
            select(ConversationSequence)
            .where(ConversationSequence.conversation_id == conversation_id)
            .with_for_update()
        )
        .scalar_one()
    )
    start = locked.next_sequence
    locked.next_sequence = start + count
    db.flush()
    return list(range(start, start + count))


def resolve_agents(db: Session, keys: list[str]) -> tuple[list[AgentDefinition], list[str], list[str]]:
    """Split mention keys into (valid_active, unknown, disabled)."""
    if not keys:
        return [], [], []
    rows = (
        db.execute(select(AgentDefinition).where(AgentDefinition.agent_key.in_(keys)))
        .scalars()
        .all()
    )
    by_key = {r.agent_key.lower(): r for r in rows}
    valid: list[AgentDefinition] = []
    unknown: list[str] = []
    disabled: list[str] = []
    for key in keys:
        agent = by_key.get(key)
        if agent is None:
            unknown.append(key)
            continue
        # Disabled agents are those with version marker or allowed_tools containing "__disabled__"
        tools = agent.allowed_tools or []
        if "__disabled__" in tools or (isinstance(tools, list) and any(t == "disabled" for t in tools)):
            disabled.append(key)
            continue
        valid.append(agent)
    return valid, unknown, disabled


def preview_text(body: str, limit: int = 240) -> str:
    cleaned = " ".join(body.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"


def create_agent_ack_task(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    agent: AgentDefinition,
    human_body: str,
    qa_run_id: str | None = None,
) -> AgentTask:
    task = AgentTask(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        agent_key=agent.agent_key,
        title=f"Ack: {preview_text(human_body, 80)}",
        status=TaskStatus.queued,
        runtime_status=AgentRuntimeStatus.idle,
        payload={
            "source": "loomcircle_mention",
            "mode": "deterministic_mock",
            "request": human_body,
        },
        result_summary="Queued deterministic acknowledgment (no live model).",
        qa_run_id=qa_run_id,
    )
    db.add(task)
    db.flush()
    return task


def build_ack_message(
    *,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    agent: AgentDefinition,
    sequence: int,
    task: AgentTask,
    unknown: list[str],
    disabled: list[str],
    qa_run_id: str | None = None,
) -> Message:
    notes: list[str] = []
    if unknown:
        notes.append(f"Unknown mentions ignored: {', '.join('@' + u for u in unknown)}.")
    if disabled:
        notes.append(f"Disabled agents skipped: {', '.join('@' + d for d in disabled)}.")
    note_suffix = (" " + " ".join(notes)) if notes else ""
    body = (
        f"@{agent.name} acknowledged. Task `{task.id}` queued "
        f"(deterministic mock — no live model run).{note_suffix}"
    )
    return Message(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.agent,
        author_agent_key=agent.agent_key,
        author_display_name=agent.name,
        body=body,
        sequence=sequence,
        mentions=[],
        event_kind="ack",
        status="delivered",
        task_event={
            "type": "ack",
            "event_kind": "ack",
            "agent_key": agent.agent_key,
            "agent_name": agent.name,
            "task_id": str(task.id),
            "status": task.status.value,
            "mode": "deterministic_mock",
            "label": "TEST SIMULATION",
            "unknown_mentions": unknown,
            "disabled_mentions": disabled,
        },
        qa_run_id=qa_run_id,
    )


def build_system_rejection(
    *,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    sequence: int,
    unknown: list[str],
    disabled: list[str],
    qa_run_id: str | None = None,
) -> Message:
    parts: list[str] = []
    if unknown:
        parts.append(f"Unknown agent(s): {', '.join('@' + u for u in unknown)}.")
    if disabled:
        parts.append(f"Disabled agent(s): {', '.join('@' + d for d in disabled)}.")
    body = "Mention rejected. " + " ".join(parts) + " No agent response was fabricated."
    return Message(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.system,
        author_display_name="LoomCircle System",
        body=body,
        sequence=sequence,
        mentions=[],
        event_kind="mention_rejected",
        status="delivered",
        task_event={
            "type": "mention_rejected",
            "event_kind": "mention_rejected",
            "status": "failed",
            "mode": "validation",
            "unknown_mentions": unknown,
            "disabled_mentions": disabled,
        },
        qa_run_id=qa_run_id,
    )


def touch_conversation(conv: Conversation, msg: Message) -> None:
    now = datetime.now(UTC)
    conv.updated_at = now
    conv.last_message_at = msg.created_at or now
    conv.last_message_preview = preview_text(msg.body)
