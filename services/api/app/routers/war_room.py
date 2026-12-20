from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.conversation import Conversation, ConversationKind, Message, MessageAuthorType
from app.models.user import Role, User
from app.security import get_current_user
from app.services import agent_runtime
from app.services.war_room import (
    allocate_sequences,
    build_system_rejection,
    extract_mentions,
    resolve_agents,
    touch_conversation,
)
from app.tenancy import assert_role, workspace_from_header

# LoomCircle (formerly "War Room"). Handlers are defined once on `core` and mounted twice:
# `/loomcircle/*` is canonical, `/war-room/*` stays as a compatibility alias (see bottom of file).
core = APIRouter()
router = APIRouter(prefix="/war-room", tags=["war-room"])
loomcircle_router = APIRouter(prefix="/loomcircle", tags=["loomcircle"])

# Analysts may read; collaboration mutations require editor+ (AUD-07).
WAR_ROOM_MUTATE_ROLES = {Role.owner, Role.admin, Role.editor, Role.moderator}
ALLOWED_CONVERSATION_STATUSES = frozenset({"active", "archived", "paused"})


class ConversationOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    kind: str
    title: str
    project_key: str | None
    message_count: int = 0
    pinned: bool = False
    archived_at: object | None = None
    status: str = "active"
    last_message_preview: str | None = None
    last_message_at: object | None = None
    participant_agent_keys: list[str] = []
    unread_count: int = 0

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    author_type: str
    author_user_id: uuid.UUID | None
    author_agent_key: str | None
    author_display_name: str | None = None
    body: str
    sequence: int
    mentions: list
    task_event: dict | None
    event_kind: str | None = None
    status: str = "delivered"
    client_message_id: str | None = None
    created_at: object

    model_config = {"from_attributes": True}


class PostMessageResult(BaseModel):
    message: MessageOut
    followups: list[MessageOut] = []


class ConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    kind: str = "war_room"
    project_key: str | None = None
    participant_agent_keys: list[str] = Field(default_factory=list)


class ConversationPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    pinned: bool | None = None
    archived: bool | None = None
    status: str | None = None


class MessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=20_000)
    client_message_id: str | None = Field(default=None, max_length=120)

    def stripped_body(self) -> str:
        return self.body.strip()


def _message_out(m: Message) -> MessageOut:
    return MessageOut(
        id=m.id,
        conversation_id=m.conversation_id,
        author_type=m.author_type.value,
        author_user_id=m.author_user_id,
        author_agent_key=m.author_agent_key,
        author_display_name=m.author_display_name,
        body=m.body,
        sequence=m.sequence,
        mentions=m.mentions or [],
        task_event=m.task_event,
        event_kind=m.event_kind,
        status=m.status or "delivered",
        client_message_id=m.client_message_id,
        created_at=m.created_at,
    )


def _conversation_out(db: Session, row: Conversation) -> ConversationOut:
    count = db.query(func.count(Message.id)).filter(Message.conversation_id == row.id).scalar() or 0
    return ConversationOut(
        id=row.id,
        workspace_id=row.workspace_id,
        kind=row.kind.value,
        title=row.title,
        project_key=row.project_key,
        message_count=int(count),
        pinned=bool(row.pinned),
        archived_at=row.archived_at,
        status=row.status or "active",
        last_message_preview=row.last_message_preview,
        last_message_at=row.last_message_at,
        participant_agent_keys=list(row.participant_agent_keys or []),
        unread_count=0,
    )


def _get_conversation(db: Session, conversation_id: uuid.UUID, workspace_id: uuid.UUID) -> Conversation:
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.workspace_id == workspace_id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@core.get("/conversations", response_model=list[ConversationOut])
def list_conversations(db: Session = Depends(get_db), ctx=Depends(workspace_from_header)):
    workspace, _ = ctx
    rows = (
        db.query(Conversation)
        .filter(Conversation.workspace_id == workspace.id)
        .order_by(Conversation.pinned.desc(), Conversation.updated_at.desc())
        .all()
    )
    return [_conversation_out(db, row) for row in rows]


@core.post("/conversations", response_model=ConversationOut)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    ctx=Depends(workspace_from_header),
):
    workspace, membership = ctx
    assert_role(membership, WAR_ROOM_MUTATE_ROLES)
    try:
        kind = ConversationKind(payload.kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid conversation kind") from exc

    # Re-open existing DM for the same single participant agent.
    keys = [k.lower() for k in payload.participant_agent_keys]
    if kind == ConversationKind.agent_dm and len(keys) != 1:
        # AUD-04: DMs require exactly one active eligible agent participant.
        raise HTTPException(
            status_code=400,
            detail={
                "code": "DM_REQUIRES_ONE_AGENT",
                "message": "Agent DM rooms require exactly one active agent participant.",
                "received": len(keys),
            },
        )
    if kind == ConversationKind.agent_dm and len(keys) == 1:
        existing = (
            db.query(Conversation)
            .filter(
                Conversation.workspace_id == workspace.id,
                Conversation.kind == ConversationKind.agent_dm,
                Conversation.archived_at.is_(None),
            )
            .all()
        )
        for row in existing:
            if list(row.participant_agent_keys or []) == keys:
                return _conversation_out(db, row)

    if keys:
        valid, unknown, disabled = resolve_agents(db, keys)
        if unknown or disabled or len(valid) != len(keys):
            detail_parts = []
            if unknown:
                detail_parts.append(f"unknown: {', '.join(unknown)}")
            if disabled:
                detail_parts.append(f"disabled: {', '.join(disabled)}")
            raise HTTPException(status_code=400, detail="Invalid participant agents: " + "; ".join(detail_parts))

    from app.models.conversation import ConversationSequence

    row = Conversation(
        workspace_id=workspace.id,
        kind=kind,
        title=payload.title,
        project_key=payload.project_key,
        created_by_user_id=user.id,
        participant_agent_keys=keys,
        pinned=False,
        status="active",
    )
    db.add(row)
    db.flush()
    db.add(ConversationSequence(conversation_id=row.id, next_sequence=1))
    db.commit()
    db.refresh(row)
    return _conversation_out(db, row)


@core.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def patch_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationPatch,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    ctx=Depends(workspace_from_header),
):
    workspace, membership = ctx
    assert_role(membership, WAR_ROOM_MUTATE_ROLES)
    conv = _get_conversation(db, conversation_id, workspace.id)
    if payload.title is not None:
        conv.title = payload.title
    if payload.pinned is not None:
        conv.pinned = payload.pinned
    if payload.archived is not None:
        if payload.archived:
            conv.archived_at = datetime.now(UTC)
            conv.status = "archived"
        else:
            conv.archived_at = None
            if conv.status == "archived":
                conv.status = "active"
    if payload.status is not None:
        if payload.status not in ALLOWED_CONVERSATION_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status '{payload.status}'")
        conv.status = payload.status
    conv.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(conv)
    return _conversation_out(db, conv)


@core.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    after_sequence: int = 0,
    limit: int = Query(default=200, ge=1, le=500),
):
    workspace, _ = ctx
    _get_conversation(db, conversation_id, workspace.id)
    rows = (
        db.query(Message)
        .filter(
            Message.conversation_id == conversation_id,
            Message.workspace_id == workspace.id,
            Message.sequence > after_sequence,
        )
        .order_by(Message.sequence.asc())
        .limit(limit)
        .all()
    )
    return [_message_out(m) for m in rows]


@core.post("/conversations/{conversation_id}/messages", response_model=PostMessageResult)
def post_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    ctx=Depends(workspace_from_header),
):
    workspace, membership = ctx
    assert_role(membership, WAR_ROOM_MUTATE_ROLES)
    conv = _get_conversation(db, conversation_id, workspace.id)
    if conv.archived_at is not None or (conv.status or "") == "archived":
        # AUD-05: archived rooms are read-only until explicitly unarchived.
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ROOM_ARCHIVED",
                "message": "Archived rooms are read-only. Unarchive the room before sending messages.",
            },
        )
    body = payload.stripped_body()
    if not body:
        raise HTTPException(status_code=422, detail="Message body cannot be empty or whitespace-only")

    # Idempotent retry: return existing human message + only contiguous non-human followups
    # until the next human message (do not leak later batches).
    if payload.client_message_id:
        existing = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation_id,
                Message.client_message_id == payload.client_message_id,
            )
            .first()
        )
        if existing:
            subsequent = (
                db.query(Message)
                .filter(
                    Message.conversation_id == conversation_id,
                    Message.sequence > existing.sequence,
                )
                .order_by(Message.sequence.asc())
                .all()
            )
            related: list[Message] = []
            for m in subsequent:
                if m.author_type == MessageAuthorType.human:
                    break
                related.append(m)
            return PostMessageResult(message=_message_out(existing), followups=[_message_out(m) for m in related])

    mentions = extract_mentions(body)
    valid, unknown, disabled = resolve_agents(db, mentions)

    # For agent_dm rooms, route to the participant even without an explicit mention.
    if conv.kind == ConversationKind.agent_dm and not mentions:
        keys = list(conv.participant_agent_keys or [])
        valid, unknown, disabled = resolve_agents(db, keys)

    # Decide how mentioned agents will actually run *before* allocating sequences:
    # live model -> one reply per agent; not configured -> a single honest system notice.
    exec_mode, exec_cfg = agent_runtime.resolve_execution(db, workspace.id) if valid else (None, None)

    need_followups = 0
    if valid:
        need_followups = 1 if exec_mode == agent_runtime.MODE_UNAVAILABLE else len(valid)
    elif unknown or disabled:
        need_followups = 1

    seqs = allocate_sequences(db, conversation_id, 1 + need_followups)
    human_seq = seqs[0]
    follow_seqs = seqs[1:]

    human = Message(
        workspace_id=workspace.id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.human,
        author_user_id=user.id,
        author_display_name=user.display_name,
        body=body,
        sequence=human_seq,
        mentions=mentions,
        status="delivered",
        client_message_id=payload.client_message_id,
        event_kind="human_message",
    )
    db.add(human)
    db.flush()

    followups: list[Message] = []
    if valid:
        # v1: synchronous execution inside the request (streaming/queueing can replace this later).
        followups.extend(
            agent_runtime.execute_agent_turn(
                db,
                mode=exec_mode,
                config=exec_cfg,
                workspace_id=workspace.id,
                conversation_id=conversation_id,
                agents=valid,
                sequences=follow_seqs,
                human_body=body,
                unknown=unknown,
                disabled=disabled,
            )
        )
    elif unknown or disabled:
        rej = build_system_rejection(
            workspace_id=workspace.id,
            conversation_id=conversation_id,
            sequence=follow_seqs[0],
            unknown=unknown,
            disabled=disabled,
        )
        db.add(rej)
        followups.append(rej)

    last = followups[-1] if followups else human
    touch_conversation(conv, last)
    db.commit()
    db.refresh(human)
    for f in followups:
        db.refresh(f)

    return PostMessageResult(message=_message_out(human), followups=[_message_out(m) for m in followups])


@core.get("/conversations/{conversation_id}/events")
async def conversation_events(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    after_sequence: int = 0,
):
    """SSE stream of new messages. Polls DB briefly then heartbeats; client may reconnect."""
    workspace, _ = ctx
    _get_conversation(db, conversation_id, workspace.id)
    workspace_id = workspace.id

    async def event_gen():
        last = after_sequence
        idle_rounds = 0
        # Short-lived stream so clients reconnect with updated cursor (works with TestClient too).
        while idle_rounds < 8:
            rows = (
                db.query(Message)
                .filter(
                    Message.conversation_id == conversation_id,
                    Message.workspace_id == workspace_id,
                    Message.sequence > last,
                )
                .order_by(Message.sequence.asc())
                .limit(100)
                .all()
            )
            if rows:
                idle_rounds = 0
                for m in rows:
                    payload = _message_out(m).model_dump(mode="json")
                    yield f"id: {m.sequence}\nevent: message\ndata: {json.dumps(payload)}\n\n"
                    last = m.sequence
            else:
                idle_rounds += 1
                yield f"event: heartbeat\ndata: {json.dumps({'after_sequence': last})}\n\n"
                await asyncio.sleep(0.25)
        yield f"event: reconnect\ndata: {json.dumps({'after_sequence': last})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


# Mount the same handlers under both prefixes (declared last so every route above is registered).
router.include_router(core)
loomcircle_router.include_router(core)