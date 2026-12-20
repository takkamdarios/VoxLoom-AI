"""Shared permission evaluation helpers (used by routers and execution policy)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.permission import ACTION_KEYS, WORKSPACE_DEFAULT_SCOPE, AgentActionPermission, scope_key_for


def scope_rows(db: Session, workspace_id: uuid.UUID, connection_id: uuid.UUID | None) -> dict[str, AgentActionPermission]:
    rows = (
        db.query(AgentActionPermission)
        .filter(
            AgentActionPermission.workspace_id == workspace_id,
            AgentActionPermission.scope_key == scope_key_for(connection_id),
        )
        .all()
    )
    return {r.action_key: r for r in rows}


def scope_version(rows: dict[str, AgentActionPermission]) -> int:
    return max((r.version for r in rows.values()), default=0)


def effective_permissions(
    db: Session, workspace_id: uuid.UUID, connection_id: uuid.UUID | None
) -> tuple[dict[str, bool], dict[str, str], int]:
    defaults = scope_rows(db, workspace_id, None)
    own = scope_rows(db, workspace_id, connection_id) if connection_id is not None else {}
    perms: dict[str, bool] = {}
    sources: dict[str, str] = {}
    for key in ACTION_KEYS:
        if key in own:
            perms[key], sources[key] = own[key].enabled, "connection"
        elif key in defaults:
            perms[key], sources[key] = defaults[key].enabled, WORKSPACE_DEFAULT_SCOPE
        else:
            perms[key], sources[key] = True, "system_default"
    version = scope_version(own if connection_id is not None else defaults)
    return perms, sources, version
