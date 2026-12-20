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
from app.services.execution_policy import evaluate_action
from app.services.permissions_eval import effective_permissions, scope_rows, scope_version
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
    perms, sources, version = effective_permissions(db, workspace.id, connection_id)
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

    rows = scope_rows(db, workspace.id, body.connection_id)
    current_version = scope_version(rows)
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

    effective_before, _, _ = effective_permissions(db, workspace.id, body.connection_id)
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
    perms, sources, version = effective_permissions(db, workspace.id, body.connection_id)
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
    workspace, membership = ctx
    base = dict(action_key=body.action_key, connection_id=body.connection_id, agent_key=body.agent_key)
    if body.action_key not in ACTION_KEYS and not is_delete_action(body.action_key):
        raise HTTPException(
            status_code=400,
            detail={"code": "UNKNOWN_ACTION_KEY", "message": "Unknown action key.", "action_keys": [body.action_key]},
        )
    if body.connection_id is not None:
        _require_connection(db, workspace.id, body.connection_id)
    decision = evaluate_action(
        db,
        workspace_id=workspace.id,
        action_key=body.action_key,
        connection_id=body.connection_id,
        agent_key=body.agent_key,
        actor_role=membership.role,
    )
    return PermissionCheckOut(allowed=decision.allowed, reasons=decision.reasons, **base)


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
