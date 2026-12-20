from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.conversation import Conversation, ConversationKind, Message, MessageAuthorType
from app.models.user import User
from app.security import get_current_user
from app.tenancy import workspace_from_header

router = APIRouter(prefix="/war-room", tags=["war-room"])

MENTION_RE = re.compile(r"@([A-Za-z][A-Za-z0-9_-]{1,63})")


class ConversationOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    kind: str
    title: str
    project_key: str | None
    message_count: int = 0

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    author_type: str
    author_user_id: uuid.UUID | None
    author_agent_key: str | None
    body: str
    sequence: int
    mentions: list
    task_event: dict | None
    created_at: object

    model_config = {"from_attributes": True}


class ConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    kind: str = "war_room"
    project_key: str | None = None


class MessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=20_000)


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(db: Session = Depends(get_db), ctx=Depends(workspace_from_header)):
    workspace, _ = ctx
    rows = (
        db.query(Conversation)
        .filter(Conversation.workspace_id == workspace.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    out: list[ConversationOut] = []
    for row in rows:
        count = (
            db.query(func.count(Message.id)).filter(Message.conversation_id == row.id).scalar() or 0
        )
        out.append(
            ConversationOut(
                id=row.id,
                workspace_id=row.workspace_id,
                kind=row.kind.value,
                title=row.title,
                project_key=row.project_key,
                message_count=int(count),
            )
        )
    return out


@router.post("/conversations", response_model=ConversationOut)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    ctx=Depends(workspace_from_header),
):
    workspace, _ = ctx
    try:
        kind = ConversationKind(payload.kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid conversation kind") from exc
    row = Conversation(
        workspace_id=workspace.id,
        kind=kind,
        title=payload.title,
        project_key=payload.project_key,
        created_by_user_id=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ConversationOut(
        id=row.id,
        workspace_id=row.workspace_id,
        kind=row.kind.value,
        title=row.title,
        project_key=row.project_key,
        message_count=0,
    )


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    after_sequence: int = 0,
):
    workspace, _ = ctx
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.workspace_id == workspace.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    rows = (
        db.query(Message)
        .filter(
            Message.conversation_id == conversation_id,
            Message.workspace_id == workspace.id,
            Message.sequence > after_sequence,
        )
        .order_by(Message.sequence.asc())
        .limit(500)
        .all()
    )
    return [
        MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            author_type=m.author_type.value,
            author_user_id=m.author_user_id,
            author_agent_key=m.author_agent_key,
            body=m.body,
            sequence=m.sequence,
            mentions=m.mentions or [],
            task_event=m.task_event,
            created_at=m.created_at,
        )
        for m in rows
    ]


@router.post("/conversations/{conversation_id}/messages", response_model=MessageOut)
def post_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    ctx=Depends(workspace_from_header),
):
    workspace, _ = ctx
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.workspace_id == workspace.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    next_seq = (
        db.query(func.coalesce(func.max(Message.sequence), 0))
        .filter(Message.conversation_id == conversation_id)
        .scalar()
        or 0
    ) + 1
    mentions = sorted({m.group(1).lower() for m in MENTION_RE.finditer(payload.body)})
    msg = Message(
        workspace_id=workspace.id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.human,
        author_user_id=user.id,
        body=payload.body,
        sequence=next_seq,
        mentions=mentions,
    )
    db.add(msg)

    # Deterministic acknowledgment when an agent is mentioned (Phase 2 scaffolding — not a live LLM).
    ack: Message | None = None
    if mentions:
        agent_key = mentions[0]
        ack = Message(
            workspace_id=workspace.id,
            conversation_id=conversation_id,
            author_type=MessageAuthorType.agent,
            author_agent_key=agent_key,
            body=(
                f"@{agent_key.capitalize()} acknowledged. "
                "Task orchestration runtime is Phase 2 — this is a persisted acknowledgment, not a completed job."
            ),
            sequence=next_seq + 1,
            mentions=[],
            task_event={
                "type": "ack",
                "agent_key": agent_key,
                "status": "queued",
                "mode": "deterministic_mock",
            },
        )
        db.add(ack)

    conv.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(msg)
    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        author_type=msg.author_type.value,
        author_user_id=msg.author_user_id,
        author_agent_key=msg.author_agent_key,
        body=msg.body,
        sequence=msg.sequence,
        mentions=msg.mentions or [],
        task_event=msg.task_event,
        created_at=msg.created_at,
    )
