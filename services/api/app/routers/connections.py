from __future__ import annotations

import math
import time
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.connection import LIVE_USABLE_STATUSES, ConnectionAccount, ConnectionStatus, ProviderKey
from app.models.user import Role
from app.providers import (
    MODE_LIVE,
    MODE_MOCK,
    PROVIDER_INDEX,
    PROVIDERS,
    AccountSnapshot,
    AdapterResult,
    get_adapter,
    get_live_adapter,
    live_adapter_available,
    missing_live_credentials,
)
from app.services.alerts import safe_emit_alert
from app.services.qa_guards import assert_connection_mocks_allowed
from app.tenancy import assert_role, workspace_from_header

router = APIRouter(prefix="/connections", tags=["connections"])

MUTATE_ROLES = {Role.owner, Role.admin, Role.editor}
MOCK_ACCOUNT_REF = "mock:default"
LIVE_ACCOUNT_REF = "live:default"

HEALTH_CATEGORIES = frozenset({"ok", "auth_failure", "timeout", "rate_limit", "network", "stale"})

Simulation = Literal["failed", "needs_permission", "expired", "revoked"]


class ConnectIn(BaseModel):
    mode: Literal["mock", "live"] = "live"
    # Mock-only QA hooks: force a non-happy outcome without any external call.
    simulate: Simulation | None = None
    qa_run_id: str | None = None


class ConnectionTestIn(BaseModel):
    simulate: Simulation | None = None


class ConnectionOut(BaseModel):
    id: uuid.UUID | None  # null => provider has never been connected in this workspace
    workspace_id: uuid.UUID
    provider_key: str
    group: str
    name: str
    note: str
    display_name: str
    account_ref: str | None
    status: str
    capabilities: list[str]
    last_verified_at: datetime | None
    last_error: str | None
    expires_at: datetime | None
    is_mock: bool
    mode: str | None  # TESTED_MOCK | LIVE | null
    live_usable: bool  # True only for a non-mock authorized_read_only / verified_write account
    qa_run_id: str | None
    has_token_ref: bool  # the token reference itself is never returned
    last_health_ping_ms: int | None = None
    last_health_checked_at: datetime | None = None
    last_health_category: str | None = None
    created_at: datetime | None
    updated_at: datetime | None


class ConnectionActionOut(BaseModel):
    ok: bool
    mode: str
    message: str
    transitions: list[str]
    connection: ConnectionOut
    # Health ping (populated by POST /connections/{id}/test only)
    ping_ms: int | None = None
    checked_at: datetime | None = None
    category: str | None = None  # ok | auth_failure | timeout | rate_limit | network | stale


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _to_out(workspace_id: uuid.UUID, spec, row: ConnectionAccount | None) -> ConnectionOut:
    if row is None:
        return ConnectionOut(
            id=None, workspace_id=workspace_id, provider_key=spec.key, group=spec.group, name=spec.name,
            note=spec.note, display_name=spec.name, account_ref=None,
            status=ConnectionStatus.disconnected.value, capabilities=[], last_verified_at=None, last_error=None,
            expires_at=None, is_mock=False, mode=None, live_usable=False, qa_run_id=None,
            has_token_ref=False, created_at=None, updated_at=None,
        )
    return ConnectionOut(
        id=row.id, workspace_id=row.workspace_id, provider_key=spec.key, group=spec.group, name=spec.name,
        note=spec.note, display_name=row.display_name, account_ref=row.account_ref, status=row.status.value,
        capabilities=list(row.capabilities or []), last_verified_at=_utc(row.last_verified_at),
        last_error=row.last_error, expires_at=_utc(row.expires_at), is_mock=row.is_mock,
        mode=MODE_MOCK if row.is_mock else MODE_LIVE,
        live_usable=(not row.is_mock) and row.status in LIVE_USABLE_STATUSES,
        qa_run_id=row.qa_run_id, has_token_ref=bool(row.encrypted_token_ref),
        last_health_ping_ms=row.last_health_ping_ms, last_health_checked_at=_utc(row.last_health_checked_at),
        last_health_category=row.last_health_category,
        created_at=_utc(row.created_at), updated_at=_utc(row.updated_at),
    )


def _snapshot(row: ConnectionAccount) -> AccountSnapshot:
    return AccountSnapshot(
        provider_key=row.provider_key.value, account_ref=row.account_ref, status=row.status,
        capabilities=tuple(row.capabilities or ()), expires_at=row.expires_at,
        last_verified_at=row.last_verified_at, last_error=row.last_error, is_mock=row.is_mock,
        metadata=dict(row.metadata_json or {}),
    )


def _apply(row: ConnectionAccount, result: AdapterResult, *, is_connect: bool = False) -> None:
    # Honesty guard: simulated accounts can never be reported as live-usable.
    if row.is_mock and result.status in LIVE_USABLE_STATUSES:
        raise HTTPException(status_code=500, detail="Mock connections cannot be reported as live-authorized")
    row.status = result.status
    row.capabilities = list(result.capabilities)
    row.last_error = result.last_error
    row.expires_at = result.expires_at
    if result.encrypted_token_ref is not None or result.clear_token or is_connect:
        row.encrypted_token_ref = result.encrypted_token_ref
    if result.verified:
        row.last_verified_at = datetime.now(UTC)
    elif result.clear_verified or is_connect:
        row.last_verified_at = None
    row.metadata_json = {**(row.metadata_json or {}), **result.metadata, "last_mode": result.mode}


def _action_out(workspace_id: uuid.UUID, row: ConnectionAccount, result: AdapterResult) -> ConnectionActionOut:
    spec = PROVIDER_INDEX[row.provider_key.value]
    return ConnectionActionOut(
        ok=result.ok, mode=result.mode, message=result.message, transitions=list(result.transitions),
        connection=_to_out(workspace_id, spec, row),
    )


def _health_category(result: AdapterResult) -> str:
    """Classify a health check. Adapters may report a precise category (e.g. timeout, rate_limit) via
    ``metadata["health_category"]``; otherwise it is derived from the resulting status."""
    hinted = (result.metadata or {}).get("health_category")
    if hinted in HEALTH_CATEGORIES:
        return hinted
    if result.ok:
        return "ok"
    status = result.status
    if status in (ConnectionStatus.revoked, ConnectionStatus.needs_permission):
        return "auth_failure"
    if status in (ConnectionStatus.expired, ConnectionStatus.disconnected, ConnectionStatus.connecting):
        return "stale"
    return "network"  # failed / unavailable: could not reach or complete the provider check


def _emit_connection_alert(
    db: Session, workspace_id: uuid.UUID, row: ConnectionAccount, *, event: str, ok: bool, message: str,
    category: str | None = None,
) -> None:
    """Best-effort alert fan-out; never raises and never affects the API response."""
    spec = PROVIDER_INDEX.get(row.provider_key.value)
    name = spec.name if spec else row.provider_key.value
    suffix = " (mock)" if row.is_mock else ""
    if event == "connected":
        severity, title = ("success", f"{name} connected{suffix}") if ok else ("error", f"{name} connection failed{suffix}")
        fp_event = "connected" if ok else "connect_failed"
    elif event == "disconnected":
        severity, title, fp_event = "info", f"{name} disconnected{suffix}", "disconnected"
    else:  # test
        severity, title = "warning", f"{name} health check failed{suffix}"
        fp_event = f"test_failed:{category}"
    safe_emit_alert(
        db, workspace_id=workspace_id, category="connection", severity=severity, title=title, body=message,
        href="/connections", fingerprint=f"connection:{row.id}:{fp_event}", qa_run_id=row.qa_run_id,
        metadata={"connection_id": str(row.id), "provider_key": row.provider_key.value, "event": event,
                  "health_category": category},
    )


def _get_account(db: Session, workspace_id: uuid.UUID, connection_id: uuid.UUID) -> ConnectionAccount:
    row = (
        db.query(ConnectionAccount)
        .filter(ConnectionAccount.id == connection_id, ConnectionAccount.workspace_id == workspace_id)
        .first()
    )
    if row is None:  # other-workspace ids are indistinguishable from missing ones
        raise HTTPException(status_code=404, detail="Connection not found")
    return row


def _adapter_for(row: ConnectionAccount):
    if row.is_mock:
        return get_adapter(row.provider_key.value)
    adapter = get_live_adapter(row.provider_key.value)
    if adapter is None:
        raise HTTPException(status_code=501, detail="No live adapter available for this connection")
    return adapter


@router.get("", response_model=list[ConnectionOut])
def list_connections(db: Session = Depends(get_db), ctx=Depends(workspace_from_header)) -> list[ConnectionOut]:
    workspace, _ = ctx
    rows = db.query(ConnectionAccount).filter(ConnectionAccount.workspace_id == workspace.id).all()
    by_provider: dict[str, list[ConnectionAccount]] = {}
    for row in rows:
        by_provider.setdefault(row.provider_key.value, []).append(row)
    out: list[ConnectionOut] = []
    for spec in PROVIDERS:
        provider_rows = sorted(by_provider.get(spec.key, []), key=lambda r: r.account_ref)
        if not provider_rows:
            out.append(_to_out(workspace.id, spec, None))
        out.extend(_to_out(workspace.id, spec, r) for r in provider_rows)
    return out


@router.post("/{provider_key}/connect", response_model=ConnectionActionOut)
def connect(
    provider_key: str,
    body: ConnectIn | None = None,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    body = body or ConnectIn()
    spec = PROVIDER_INDEX.get(provider_key)
    if spec is None:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{provider_key}'")
    assert_connection_mocks_allowed(mode=body.mode, simulate=body.simulate, qa_run_id=body.qa_run_id)

    if body.mode == "live":
        if body.simulate:
            raise HTTPException(status_code=422, detail="simulate is only valid for mock mode")
        missing = missing_live_credentials(provider_key)
        if missing:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "BLOCKED_EXTERNAL",
                    "provider_key": provider_key,
                    "message": (
                        f"Live {spec.name} connection is blocked: required credentials are not configured. "
                        "No connection was created."
                    ),
                    "missing_credentials": missing,
                },
            )
        live_adapter = get_live_adapter(provider_key)
        if live_adapter is None or not live_adapter_available(provider_key):
            raise HTTPException(
                status_code=501,
                detail={
                    "code": "LIVE_NOT_IMPLEMENTED",
                    "provider_key": provider_key,
                    "message": f"A live {spec.name} adapter is not implemented yet. No connection was created.",
                },
            )
        row = (
            db.query(ConnectionAccount)
            .filter(
                ConnectionAccount.workspace_id == workspace.id,
                ConnectionAccount.provider_key == ProviderKey(provider_key),
                ConnectionAccount.account_ref == LIVE_ACCOUNT_REF,
            )
            .first()
        )
        if row is None:
            row = ConnectionAccount(
                id=uuid.uuid4(), workspace_id=workspace.id, provider_key=ProviderKey(provider_key),
                display_name=spec.name, account_ref=LIVE_ACCOUNT_REF,
                is_mock=False, capabilities=[], metadata_json={},
            )
            row.status = ConnectionStatus.connecting
            db.add(row)
        row.qa_run_id = body.qa_run_id
        result = live_adapter.connect(spec, LIVE_ACCOUNT_REF, None)
        _apply(row, result, is_connect=True)
        db.commit()
        db.refresh(row)
        out = _action_out(workspace.id, row, result)
        _emit_connection_alert(db, workspace.id, row, event="connected", ok=result.ok, message=result.message)
        return out

    # Explicit mock path (QA / tests only — product UI does not call this).
    row = (
        db.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == workspace.id,
            ConnectionAccount.provider_key == ProviderKey(provider_key),
            ConnectionAccount.account_ref == MOCK_ACCOUNT_REF,
        )
        .first()
    )
    if row is None:
        row = ConnectionAccount(
            id=uuid.uuid4(), workspace_id=workspace.id, provider_key=ProviderKey(provider_key),
            display_name=f"{spec.name} (mock account)", account_ref=MOCK_ACCOUNT_REF,
            is_mock=True, capabilities=[], metadata_json={},
        )
        row.status = ConnectionStatus.connecting
        db.add(row)
    row.qa_run_id = body.qa_run_id
    result = get_adapter(provider_key).connect(spec, MOCK_ACCOUNT_REF, body.simulate)
    _apply(row, result, is_connect=True)
    db.commit()
    db.refresh(row)
    out = _action_out(workspace.id, row, result)
    _emit_connection_alert(db, workspace.id, row, event="connected", ok=result.ok, message=result.message)
    return out


@router.post("/{connection_id}/test", response_model=ConnectionActionOut)
def test_connection(
    connection_id: uuid.UUID,
    body: ConnectionTestIn | None = None,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    row = _get_account(db, workspace.id, connection_id)
    if body and body.simulate and not row.is_mock:
        raise HTTPException(status_code=422, detail="simulate is only valid for mock connections")
    started = time.perf_counter()
    result = _adapter_for(row).test(_snapshot(row), body.simulate if body else None)
    ping_ms = max(0, math.ceil((time.perf_counter() - started) * 1000))
    checked_at = datetime.now(UTC)
    category = _health_category(result)
    _apply(row, result)
    row.last_health_ping_ms = ping_ms
    row.last_health_checked_at = checked_at
    row.last_health_category = category
    db.commit()
    db.refresh(row)
    out = _action_out(workspace.id, row, result)
    out.ping_ms, out.checked_at, out.category = ping_ms, checked_at, category
    if category != "ok" and row.status not in (ConnectionStatus.disconnected, ConnectionStatus.connecting):
        _emit_connection_alert(
            db, workspace.id, row, event="test", ok=False, message=result.message, category=category
        )
    return out


@router.post("/{connection_id}/refresh", response_model=ConnectionActionOut)
def refresh_connection(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    row = _get_account(db, workspace.id, connection_id)
    result = _adapter_for(row).refresh(_snapshot(row))
    _apply(row, result)
    db.commit()
    db.refresh(row)
    return _action_out(workspace.id, row, result)


@router.post("/{connection_id}/disconnect", response_model=ConnectionActionOut)
def disconnect_connection(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    row = _get_account(db, workspace.id, connection_id)
    result = _adapter_for(row).disconnect(_snapshot(row))
    _apply(row, result)
    db.commit()
    db.refresh(row)
    out = _action_out(workspace.id, row, result)
    _emit_connection_alert(db, workspace.id, row, event="disconnected", ok=result.ok, message=result.message)
    return out
