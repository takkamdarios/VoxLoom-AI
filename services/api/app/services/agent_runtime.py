"""LoomCircle agent runtime — real model execution for @mentions and agent DMs.

Default path (``AGENT_RUNTIME_MODE`` unset/``auto``):
  * OpenAI key available (workspace BYOK from Connections, else ``OPENAI_API_KEY`` env)
    -> call OpenAI chat completions with the agent's catalog system prompt + recent
    conversation context and persist the model's real reply.
  * No key -> one honest *system* message saying AI execution is not configured.
    Nothing is attributed to an agent and no task is created, because nothing ran.
  * Provider error (bad key, rate limit, timeout...) -> an honest system message per
    agent with a safe error category. Upstream bodies and keys are never echoed.

``AGENT_RUNTIME_MODE=simulation`` keeps the old deterministic, clearly labelled
TEST SIMULATION acknowledgements for demos/QA. It is never selected implicitly.

v1 is synchronous (runs inside the request). Streaming / queueing can replace
``execute_agent_turn`` later without touching the router contract.
"""

from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import httpx
from sqlalchemy.orm import Session

from app.models.agent import AgentDefinition, AgentRuntimeStatus, AgentTask, TaskStatus
from app.models.conversation import Message, MessageAuthorType
from app.services.provider_creds import get_cred, load_workspace_secrets, resolve_credentials
from app.services.war_room import (
    build_ack_message,
    create_agent_ack_task,
    preview_text,
)

MODE_LIVE = "live"
MODE_UNAVAILABLE = "unavailable"
MODE_SIMULATION = "simulation"

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
HISTORY_LIMIT = 20  # last N messages sent as conversation context
MAX_PARALLEL_AGENTS = 4
MAX_TIMEOUT_SECONDS = 90.0

SYSTEM_AUTHOR_NAME = "LoomCircle System"
NOT_CONFIGURED_CODE = "AI_NOT_CONFIGURED"


@dataclass(frozen=True)
class OpenAIConfig:
    api_key: str = field(repr=False)
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    source: str = "env"  # "workspace" (BYOK) | "env"


@dataclass(frozen=True)
class AgentReply:
    ok: bool
    content: str = ""
    code: str | None = None  # auth_failure | rate_limit | timeout | network | upstream_error | empty_response
    detail: str | None = None  # safe, human-readable; never contains keys or upstream bodies
    model: str | None = None
    usage: dict | None = None


class AgentRuntimeError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------
def runtime_mode_override() -> str:
    return (os.environ.get("AGENT_RUNTIME_MODE") or "auto").strip().lower()


def resolve_openai_config(db: Session, workspace_id: uuid.UUID) -> OpenAIConfig | None:
    """Workspace BYOK key wins over the process env; None when no key is available."""
    try:
        creds = resolve_credentials(db, workspace_id, "openai")  # env first, workspace BYOK overrides
        workspace_key = (load_workspace_secrets(db, workspace_id, "openai").get("OPENAI_API_KEY") or "").strip()
    except Exception:  # noqa: BLE001 - vault/decrypt problems must degrade to "not configured"
        creds, workspace_key = {}, ""
    key = (creds.get("OPENAI_API_KEY") or "").strip()
    if not key:
        return None
    from_workspace = bool(workspace_key)
    base_url = (creds.get("OPENAI_BASE_URL") or get_cred("OPENAI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    model = (creds.get("OPENAI_MODEL") or get_cred("OPENAI_MODEL") or DEFAULT_MODEL).strip()
    return OpenAIConfig(
        api_key=key,
        base_url=base_url,
        model=model or DEFAULT_MODEL,
        source="workspace" if from_workspace else "env",
    )


def resolve_execution(db: Session, workspace_id: uuid.UUID) -> tuple[str, OpenAIConfig | None]:
    """Pick how mentioned agents run for this workspace: (mode, config)."""
    if runtime_mode_override() == MODE_SIMULATION:
        return MODE_SIMULATION, None
    config = resolve_openai_config(db, workspace_id)
    if config is None:
        return MODE_UNAVAILABLE, None
    return MODE_LIVE, config


# --------------------------------------------------------------------------------------
# Prompt construction + OpenAI call
# --------------------------------------------------------------------------------------
def build_system_prompt(agent: AgentDefinition) -> str:
    return (
        f"{agent.system_instruction}\n\n"
        f"You are @{agent.agent_key} ({agent.name}), an AI agent in the {agent.department} department, "
        "working inside LoomCircle, a multi-agent collaboration room for a creator workspace.\n"
        f"Your role: {agent.role_description}\n"
        "Rules: always make clear you are an AI agent; reply in the language the user wrote in; be concise and "
        "actionable. This runtime gives you NO tools, data access or publishing ability, so never claim to have "
        "run a tool, read metrics, published, scheduled or approved anything. If you lack data, say so and say what "
        "you would need. Other agents may appear in the transcript as '[@key]'; only speak as yourself."
    )


def load_history(db: Session, conversation_id: uuid.UUID, limit: int = HISTORY_LIMIT) -> list[Message]:
    rows = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.sequence.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows


def build_chat_messages(agent: AgentDefinition, history: list[Message]) -> list[dict[str, str]]:
    """OpenAI chat messages: system prompt + recent context from this agent's point of view."""
    messages: list[dict[str, str]] = [{"role": "system", "content": build_system_prompt(agent)}]
    for m in history:
        if m.author_type == MessageAuthorType.human:
            who = m.author_display_name or "User"
            messages.append({"role": "user", "content": f"{who}: {m.body}"})
        elif m.author_type == MessageAuthorType.agent and m.event_kind == "agent_reply":
            if m.author_agent_key == agent.agent_key:
                messages.append({"role": "assistant", "content": m.body})
            else:
                messages.append({"role": "user", "content": f"[@{m.author_agent_key}] {m.body}"})
        # System notices (rejections, "AI not configured", errors) and simulated acks are not context.
    return messages


def _chat_completion(config: OpenAIConfig, messages: list[dict[str, str]], *, timeout_seconds: float) -> dict:
    """POST /chat/completions. Raises AgentRuntimeError with a safe message on any failure."""
    timeout = httpx.Timeout(min(max(timeout_seconds, 5.0), MAX_TIMEOUT_SECONDS), connect=10.0)
    try:
        with httpx.Client(timeout=timeout) as client:
            res = client.post(
                f"{config.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {config.api_key}"},
                json={"model": config.model, "messages": messages},
            )
    except httpx.TimeoutException as exc:
        raise AgentRuntimeError("timeout", "The AI provider timed out.") from exc
    except httpx.HTTPError as exc:
        raise AgentRuntimeError("network", f"Network error reaching the AI provider ({exc.__class__.__name__}).") from exc

    if res.status_code in (401, 403):
        raise AgentRuntimeError("auth_failure", "The AI provider rejected the API key.")
    if res.status_code == 429:
        raise AgentRuntimeError("rate_limit", "The AI provider rate limit or quota was reached.")
    if res.status_code >= 500:
        raise AgentRuntimeError("upstream_error", f"The AI provider returned a server error ({res.status_code}).")
    if res.status_code >= 400:
        raise AgentRuntimeError("upstream_error", f"The AI provider rejected the request (HTTP {res.status_code}).")
    try:
        return res.json()
    except ValueError as exc:
        raise AgentRuntimeError("upstream_error", "The AI provider returned an unreadable response.") from exc


def generate_agent_reply(
    config: OpenAIConfig,
    agent: AgentDefinition,
    history: list[Message],
) -> AgentReply:
    """Call the model for one agent. Never raises; failures come back as ``AgentReply(ok=False)``."""
    messages = build_chat_messages(agent, history)
    try:
        data = _chat_completion(config, messages, timeout_seconds=float(agent.timeout_seconds or 60))
    except AgentRuntimeError as err:
        return AgentReply(ok=False, code=err.code, detail=err.detail, model=config.model)
    try:
        content = (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError):
        content = ""
    if not content:
        return AgentReply(
            ok=False, code="empty_response", detail="The AI provider returned an empty reply.", model=config.model
        )
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else None
    return AgentReply(ok=True, content=content, model=str(data.get("model") or config.model), usage=usage)


# --------------------------------------------------------------------------------------
# Message builders
# --------------------------------------------------------------------------------------
def _mention_footnote(unknown: list[str], disabled: list[str]) -> str:
    notes: list[str] = []
    if unknown:
        notes.append(f"Unknown mentions ignored: {', '.join('@' + u for u in unknown)}.")
    if disabled:
        notes.append(f"Disabled agents skipped: {', '.join('@' + d for d in disabled)}.")
    return ("\n\n_" + " ".join(notes) + "_") if notes else ""


def build_unavailable_message(
    *,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    sequence: int,
    agents: list[AgentDefinition],
    unknown: list[str],
    disabled: list[str],
) -> Message:
    names = ", ".join(f"@{a.agent_key}" for a in agents)
    body = (
        f"AI execution is not configured, so no agent replied ({names}). "
        "An operator must set OPENAI_API_KEY on the API server, or a workspace owner can add an OpenAI key under "
        "Connections. No agent response was fabricated."
        + _mention_footnote(unknown, disabled)
    )
    return Message(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.system,
        author_display_name=SYSTEM_AUTHOR_NAME,
        body=body,
        sequence=sequence,
        mentions=[],
        event_kind="ai_unavailable",
        status="delivered",
        task_event={
            "type": "ai_unavailable",
            "event_kind": "ai_unavailable",
            "status": "blocked",
            "mode": MODE_UNAVAILABLE,
            "code": NOT_CONFIGURED_CODE,
            "agent_keys": [a.agent_key for a in agents],
            "unknown_mentions": unknown,
            "disabled_mentions": disabled,
        },
    )


def _agent_reply_message(
    *,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    agent: AgentDefinition,
    sequence: int,
    task: AgentTask,
    reply: AgentReply,
    unknown: list[str],
    disabled: list[str],
) -> Message:
    return Message(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.agent,
        author_agent_key=agent.agent_key,
        author_display_name=agent.name,
        body=reply.content + _mention_footnote(unknown, disabled),
        sequence=sequence,
        mentions=[],
        event_kind="agent_reply",
        status="delivered",
        task_event={
            "type": "agent_reply",
            "event_kind": "agent_reply",
            "agent_key": agent.agent_key,
            "agent_name": agent.name,
            "task_id": str(task.id),
            "status": task.status.value,
            "mode": MODE_LIVE,
            "provider": "openai",
            "model": reply.model,
            "unknown_mentions": unknown,
            "disabled_mentions": disabled,
        },
    )


def _agent_error_message(
    *,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    agent: AgentDefinition,
    sequence: int,
    task: AgentTask,
    reply: AgentReply,
    unknown: list[str],
    disabled: list[str],
) -> Message:
    body = (
        f"@{agent.agent_key} could not respond: {reply.detail} "
        "No agent response was fabricated. Check the OpenAI key/quota and try again."
        + _mention_footnote(unknown, disabled)
    )
    return Message(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        author_type=MessageAuthorType.system,
        author_display_name=SYSTEM_AUTHOR_NAME,
        body=body,
        sequence=sequence,
        mentions=[],
        event_kind="agent_error",
        status="delivered",
        task_event={
            "type": "agent_error",
            "event_kind": "agent_error",
            "agent_key": agent.agent_key,
            "agent_name": agent.name,
            "task_id": str(task.id),
            "status": "failed",
            "mode": MODE_LIVE,
            "provider": "openai",
            "code": reply.code,
            "unknown_mentions": unknown,
            "disabled_mentions": disabled,
        },
    )


# --------------------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------------------
def execute_agent_turn(
    db: Session,
    *,
    mode: str | None,
    config: OpenAIConfig | None,
    workspace_id: uuid.UUID,
    conversation_id: uuid.UUID,
    agents: list[AgentDefinition],
    sequences: list[int],
    human_body: str,
    unknown: list[str],
    disabled: list[str],
) -> list[Message]:
    """Produce the follow-up messages for one human message. Adds them (and tasks) to ``db``.

    ``sequences`` must already be allocated: one per agent for live/simulation, exactly one
    for ``unavailable``. The caller commits.
    """
    if mode == MODE_UNAVAILABLE or (mode == MODE_LIVE and config is None):
        msg = build_unavailable_message(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            sequence=sequences[0],
            agents=agents,
            unknown=unknown,
            disabled=disabled,
        )
        db.add(msg)
        return [msg]

    if mode == MODE_SIMULATION:
        out: list[Message] = []
        for agent, seq in zip(agents, sequences, strict=True):
            task = create_agent_ack_task(
                db, workspace_id=workspace_id, conversation_id=conversation_id, agent=agent, human_body=human_body
            )
            ack = build_ack_message(
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                agent=agent,
                sequence=seq,
                task=task,
                unknown=unknown,
                disabled=disabled,
            )
            db.add(ack)
            out.append(ack)
        return out

    assert config is not None
    history = load_history(db, conversation_id)
    tasks: list[AgentTask] = []
    for agent in agents:
        task = AgentTask(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            agent_key=agent.agent_key,
            title=f"Reply: {preview_text(human_body, 80)}",
            status=TaskStatus.running,
            runtime_status=AgentRuntimeStatus.running,
            payload={
                "source": "loomcircle_mention",
                "mode": MODE_LIVE,
                "provider": "openai",
                "model": config.model,
                "request": human_body,
            },
        )
        db.add(task)
        tasks.append(task)
    db.flush()

    # Model calls need no DB access, so they can run concurrently (cap keeps provider load sane).
    if len(agents) == 1:
        replies = [generate_agent_reply(config, agents[0], history)]
    else:
        with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL_AGENTS, len(agents))) as pool:
            replies = list(pool.map(lambda a: generate_agent_reply(config, a, history), agents))

    messages: list[Message] = []
    for agent, seq, task, reply in zip(agents, sequences, tasks, replies, strict=True):
        if reply.ok:
            task.status = TaskStatus.succeeded
            task.runtime_status = AgentRuntimeStatus.idle
            task.result_summary = preview_text(reply.content, 500)
            if reply.usage:
                task.payload = {**(task.payload or {}), "usage": reply.usage}
            msg = _agent_reply_message(
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                agent=agent,
                sequence=seq,
                task=task,
                reply=reply,
                unknown=unknown,
                disabled=disabled,
            )
        else:
            task.status = TaskStatus.failed
            task.runtime_status = AgentRuntimeStatus.error
            task.error_summary = f"{reply.code}: {reply.detail}"
            msg = _agent_error_message(
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                agent=agent,
                sequence=seq,
                task=task,
                reply=reply,
                unknown=unknown,
                disabled=disabled,
            )
        db.add(msg)
        messages.append(msg)
    db.flush()
    return messages
