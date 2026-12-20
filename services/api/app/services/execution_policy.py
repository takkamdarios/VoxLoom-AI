"""Authoritative execution-policy checks for consequential agent actions (AUD-02, AUD-08)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.agents.registry import AGENTS
from app.config import get_settings
from app.models.connection import LIVE_USABLE_STATUSES, ConnectionAccount
from app.models.permission import ACTION_KEYS, is_delete_action
from app.models.user import Role
from app.services.permissions_eval import effective_permissions

KNOWN_AGENT_KEYS = frozenset(a["agent_key"] for a in AGENTS)
# Governance agents that must never publish / write externally.
PUBLISH_DENIED_AGENTS = frozenset({"guardian", "judge", "sentinel", "atlas"})
PUBLISH_ACTIONS = frozenset(
    {
        "publish_approved_posts",
        "schedule_posts",
        "create_posts",
        "edit_posts",
        "create_comments",
        "reply_to_comments",
        "draft_replies",
        "respond_to_messages",
        "generate_edit_media",
    }
)
# Roles that cannot authorize external write actions even if a preference row is on.
WRITE_DENIED_ROLES = frozenset({Role.analyst, Role.moderator})


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reasons: list[str]


def evaluate_action(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    action_key: str,
    connection_id: uuid.UUID | None,
    agent_key: str | None,
    actor_role: Role | None = None,
) -> PolicyDecision:
    reasons: list[str] = []

    if is_delete_action(action_key):
        return PolicyDecision(False, ["delete_actions_forbidden: agents can never delete posts, comments or messages"])

    if action_key not in ACTION_KEYS:
        return PolicyDecision(False, [f"unknown_action: '{action_key}'"])

    if agent_key is not None and agent_key not in KNOWN_AGENT_KEYS:
        reasons.append(f"unknown_agent: '{agent_key}' is not a registered agent")

    if agent_key is not None and agent_key.lower() in PUBLISH_DENIED_AGENTS and action_key in PUBLISH_ACTIONS:
        reasons.append(f"agent_denied: '{agent_key}' cannot perform {action_key}")

    if actor_role is not None and actor_role in WRITE_DENIED_ROLES and action_key in PUBLISH_ACTIONS:
        reasons.append(f"role_denied: {actor_role.value} cannot authorize {action_key}")

    settings = get_settings()
    if action_key in PUBLISH_ACTIONS and not settings.external_writes_enabled:
        reasons.append("external_writes_disabled: EXTERNAL_WRITES_ENABLED is false")

    account: ConnectionAccount | None = None
    if connection_id is not None:
        account = (
            db.query(ConnectionAccount)
            .filter(ConnectionAccount.id == connection_id, ConnectionAccount.workspace_id == workspace_id)
            .first()
        )
        if account is None:
            reasons.append("connection_not_found: account missing or not in this workspace")
        elif action_key in PUBLISH_ACTIONS:
            if account.is_mock:
                reasons.append("mock_account_denied: mock connections cannot authorize live write actions")
            if account.status not in LIVE_USABLE_STATUSES:
                reasons.append(f"account_not_usable: status is {account.status.value}")
    elif action_key in PUBLISH_ACTIONS:
        reasons.append("connection_required: publish/write actions need a verified live account")

    perms, sources, _ = effective_permissions(db, workspace_id, connection_id)
    if action_key in perms and not perms[action_key]:
        reasons.append(f"disabled_by_{sources[action_key]}")

    return PolicyDecision(allowed=not reasons, reasons=reasons)
