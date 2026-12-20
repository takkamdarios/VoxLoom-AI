from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.registry import AGENTS
from app.db import get_db
from app.models.connection import ConnectionAccount
from app.models.permission import (
    ACTION_KEYS,
    FORBIDDEN_ACTION_KEYS,
    WORKSPACE_DEFAULT_SCOPE,
    AgentActionPermission,
    PermissionAudit,
    is_delete_action,
    scope_key_for,
)
from app.models.user import Role, User
from app.security import get_current_user
from app.tenancy import assert_role, workspace_from_header

router = APIRouter(prefix="/permissions", tags=["permissions"])

ADMIN_ROLES = {Role.owner, Role.admin}
KNOWN_AGENT_KEYS = frozenset(a["agent_key"] for a in AGENTS)


class PermissionsOut(BaseModel):
    workspace_id: uuid.UUID
    connection_id: uuid.UUID | None
    version: int  # scope version (0 => nothing stored yet, all defaults)
    permissions: dict[str, bool]
    sources: dict[str, str]  # action_key -> connection | workspace_default | system_default
    forbidden_actions: list[str]


class PermissionsUpdateIn(BaseModel):
    connection_id: uuid.UUID | None = None
    permissions: dict[str, bool] = Field(min_length=1)
    expected_version: int | None = Field(default=None, ge=0)


class PermissionCheckIn(BaseModel):
    action_key: str = Field(min_length=1, max_length=64)
    connection_id: uuid.UUID | None = None
    agent_key: str | None = Field(default=None, max_length=64)


class PermissionCheckOut(BaseModel):
    allowed: bool
    action_key: str
    connection_id: uuid.UUID | None
    agent_key: str | None
    reasons: list[str]


class PermissionAuditOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    connection_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    action_key: str
    old_value: bool | None
    new_value: bool
    created_at: datetime | None


def _require_connection(db: Session, workspace_id: uuid.UUID, connection_id: uuid.UUID | None) -> None:
    if connection_id is None:
        return
    found = (
        db.query(ConnectionAccount.id)
        .filter(ConnectionAccount.id == connection_id, ConnectionAccount.workspace_id == workspace_id)
        .first()
    )
    if found is None:  # other-workspace ids look identical to missing ones
        raise HTTPException(status_code=404, detail="Connection not found")


def _scope_rows(db: Session, workspace_id: uuid.UUID, connection_id: uuid.UUID | None) -> dict[str, AgentActionPermission]:
    rows = (
        db.query(AgentActionPermission)
        .filter(
            AgentActionPermission.workspace_id == workspace_id,
            AgentActionPermission.scope_key == scope_key_for(connection_id),
        )
        .all()
    )
    return {r.action_key: r for r in rows}


def _scope_version(rows: dict[str, AgentActionPermission]) -> int:
    return max((r.version for r in rows.values()), default=0)


def _effective(
    db: Session, workspace_id: uuid.UUID, connection_id: uuid.UUID | None
) -> tuple[dict[str, bool], dict[str, str], int]:
    defaults = _scope_rows(db, workspace_id, None)
    own = _scope_rows(db, workspace_id, connection_id) if connection_id is not None else {}
    perms: dict[str, bool] = {}
    sources: dict[str, str] = {}
    for key in ACTION_KEYS:
        if key in own:
            perms[key], sources[key] = own[key].enabled, "connection"
        elif key in defaults:
            perms[key], sources[key] = defaults[key].enabled, WORKSPACE_DEFAULT_SCOPE
        else:
            perms[key], sources[key] = True, "system_default"
    version = _scope_version(own if connection_id is not None else defaults)
    return perms, sources, version


def _validate_keys(keys: list[str]) -> None:
    deleting = [k for k in keys if is_delete_action(k)]
    if deleting:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "DELETE_ACTIONS_FORBIDDEN",
                "message": "Delete actions do not exist and can never be granted to agents.",
                "action_keys": sorted(deleting),
            },
        )
    unknown = [k for k in keys if k not in ACTION_KEYS]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail={"code": "UNKNOWN_ACTION_KEY", "message": "Unknown action key.", "action_keys": sorted(unknown)},
        )


@router.get("", response_model=PermissionsOut)
def list_permissions(
    connection_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> PermissionsOut:
    workspace, _ = ctx
    _require_connection(db, workspace.id, connection_id)
    perms, sources, version = _effective(db, workspace.id, connection_id)
    return PermissionsOut(
        workspace_id=workspace.id, connection_id=connection_id, version=version, permissions=perms,
        sources=sources, forbidden_actions=list(FORBIDDEN_ACTION_KEYS),
    )


@router.put("", response_model=PermissionsOut)
def update_permissions(
    body: PermissionsUpdateIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> PermissionsOut:
    workspace, membership = ctx
    assert_role(membership, ADMIN_ROLES)
    _validate_keys(list(body.permissions))
    _require_connection(db, workspace.id, body.connection_id)

    rows = _scope_rows(db, workspace.id, body.connection_id)
    current_version = _scope_version(rows)
    if body.expected_version is not None and body.expected_version != current_version:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "VERSION_CONFLICT",
                "message": "Permissions changed since you loaded them. Reload and retry.",
                "current_version": current_version,
                "expected_version": body.expected_version,
            },
        )

    effective_before, _, _ = _effective(db, workspace.id, body.connection_id)
    new_version = current_version + 1
    changed: list[str] = []
    for key, value in body.permissions.items():
        row = rows.get(key)
        if row is not None and row.enabled == value:
            continue
        old_value = effective_before[key]
        if row is None:
            db.add(
                AgentActionPermission(
                    id=uuid.uuid4(), workspace_id=workspace.id, connection_id=body.connection_id,
                    scope_key=scope_key_for(body.connection_id), action_key=key, enabled=value,
                    version=new_version, updated_by_user_id=user.id,
                )
            )
        else:
            row.enabled = value
            row.version = new_version
            row.updated_by_user_id = user.id
            row.updated_at = datetime.now(UTC)
        db.add(
            PermissionAudit(
                id=uuid.uuid4(), workspace_id=workspace.id, connection_id=body.connection_id,
                actor_user_id=user.id, action_key=key, old_value=old_value, new_value=value,
            )
        )
        changed.append(key)

    if changed:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail={"code": "VERSION_CONFLICT", "message": "Concurrent permission update. Reload and retry."},
            )
    perms, sources, version = _effective(db, workspace.id, body.connection_id)
    return PermissionsOut(
        workspace_id=workspace.id, connection_id=body.connection_id, version=version, permissions=perms,
        sources=sources, forbidden_actions=list(FORBIDDEN_ACTION_KEYS),
    )


@router.post("/check", response_model=PermissionCheckOut)
def check_permission(
    body: PermissionCheckIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> PermissionCheckOut:
    workspace, _ = ctx
    base = dict(action_key=body.action_key, connection_id=body.connection_id, agent_key=body.agent_key)
    if is_delete_action(body.action_key):
        # Never grantable, regardless of any stored row.
        return PermissionCheckOut(
            allowed=False, reasons=["delete_actions_forbidden: agents can never delete posts, comments or messages"],
            **base,
        )
    if body.action_key not in ACTION_KEYS:
        raise HTTPException(
            status_code=400,
            detail={"code": "UNKNOWN_ACTION_KEY", "message": "Unknown action key.", "action_keys": [body.action_key]},
        )
    _require_connection(db, workspace.id, body.connection_id)

    reasons: list[str] = []
    if body.agent_key is not None and body.agent_key not in KNOWN_AGENT_KEYS:
        reasons.append(f"unknown_agent: '{body.agent_key}' is not a registered agent")
    perms, sources, _ = _effective(db, workspace.id, body.connection_id)
    if not perms[body.action_key]:
        reasons.append(f"disabled_by_{sources[body.action_key]}")
    return PermissionCheckOut(allowed=not reasons, reasons=reasons, **base)


@router.get("/audit", response_model=list[PermissionAuditOut])
def list_audit(
    connection_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> list[PermissionAuditOut]:
    workspace, membership = ctx
    assert_role(membership, ADMIN_ROLES)
    q = db.query(PermissionAudit).filter(PermissionAudit.workspace_id == workspace.id)
    if connection_id is not None:
        q = q.filter(PermissionAudit.connection_id == connection_id)
    rows = q.order_by(PermissionAudit.created_at.desc(), PermissionAudit.id).limit(limit).all()
    return [
        PermissionAuditOut(
            id=r.id, workspace_id=r.workspace_id, connection_id=r.connection_id, actor_user_id=r.actor_user_id,
            action_key=r.action_key, old_value=r.old_value, new_value=r.new_value, created_at=r.created_at,
        )
        for r in rows
    ]
