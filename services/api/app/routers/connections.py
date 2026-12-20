from __future__ import annotations

import math
import time
import uuid
from datetime import UTC, datetime
from typing import Any, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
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
from app.providers.oauth_flow import (
    OAUTH_PROVIDERS,
    account_ref_for,
    build_authorize_url,
    exchange_code,
    fetch_identity,
    pkce_mode_for,
    probe_identity,
    refresh_token,
    revoke_token,
)
from app.services.alerts import safe_emit_alert
from app.services.oauth import consume_oauth_state, create_oauth_state
from app.services import provider_creds
from app.services.qa_guards import assert_connection_mocks_allowed
from app.services import token_vault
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
    # Setup honesty (names only — never secret values)
    missing_credentials: list[str] = []
    live_adapter_ready: bool = False
    live_connect_available: bool = False
    # True when workspace UI (or env) has the app/API credentials needed to Connect.
    credentials_configured: bool = False
    # UI form fields for Configure (never includes secret values). Empty for social OAuth.
    credential_fields: list[dict[str, Any]] = []
    # Owner/admin Platform apps setup fields (names only). Influencer UI ignores these.
    platform_oauth_fields: list[dict[str, Any]] = []
    # Exact redirect URI to register on TikTok/Meta/Google for this install.
    oauth_redirect_uri: str | None = None
    profile_url: str | None = None
    granted_scopes: list[str] = []
    metadata: dict[str, Any] = {}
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
    # Present when the operator must leave the app to finish provider consent.
    authorization_url: str | None = None


class ProviderCredentialsIn(BaseModel):
    """Operator-supplied app/API credentials from the Connections UI. Values never echoed back."""

    fields: dict[str, str]


class ProviderCredentialsOut(BaseModel):
    ok: bool
    provider_key: str
    configured_keys: list[str]
    missing_credentials: list[str]
    live_connect_available: bool
    message: str


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _setup_flags(db: Session, workspace_id: uuid.UUID, provider_key: str) -> tuple[list[str], bool, bool, bool]:
    resolved = provider_creds.resolve_credentials(db, workspace_id, provider_key)
    missing = missing_live_credentials(provider_key, resolved=resolved)
    adapter_ready = live_adapter_available(provider_key)
    configured = adapter_ready and not missing
    return missing, adapter_ready, configured, configured


def _to_out(db: Session, workspace_id: uuid.UUID, spec, row: ConnectionAccount | None) -> ConnectionOut:
    missing, adapter_ready, configured, connectable = _setup_flags(db, workspace_id, spec.key)
    fields = provider_creds.field_schema(spec.key)
    platform_fields = provider_creds.platform_oauth_schema(spec.key)
    # Creators never see env var names on social cards; Settings → Networks uses platform_oauth_fields.
    public_missing = [] if spec.key in provider_creds.OAUTH_PLATFORM_PROVIDERS else missing
    redirect = _oauth_redirect_uri(spec.key) if spec.key in OAUTH_PROVIDERS else None
    if row is None:
        return ConnectionOut(
            id=None, workspace_id=workspace_id, provider_key=spec.key, group=spec.group, name=spec.name,
            note=spec.note, display_name=spec.name, account_ref=None,
            status=ConnectionStatus.disconnected.value, capabilities=[], last_verified_at=None, last_error=None,
            expires_at=None, is_mock=False, mode=None, live_usable=False, qa_run_id=None,
            has_token_ref=False, missing_credentials=public_missing, live_adapter_ready=adapter_ready,
            live_connect_available=connectable, credentials_configured=configured,
            credential_fields=fields, platform_oauth_fields=platform_fields,
            oauth_redirect_uri=redirect, profile_url=None, granted_scopes=[], metadata={},
            created_at=None, updated_at=None,
        )
    meta = dict(row.metadata_json or {})
    if row.profile_url and "profile_url" not in meta:
        meta["profile_url"] = row.profile_url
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
        missing_credentials=public_missing, live_adapter_ready=adapter_ready, live_connect_available=connectable,
        credentials_configured=configured, credential_fields=fields, platform_oauth_fields=platform_fields,
        oauth_redirect_uri=redirect, profile_url=row.profile_url or meta.get("profile_url"),
        granted_scopes=list(row.granted_scopes or meta.get("granted_scopes") or []),
        metadata=meta,
        created_at=_utc(row.created_at), updated_at=_utc(row.updated_at),
    )


def _oauth_redirect_uri(provider_key: str) -> str:
    settings = get_settings()
    overrides = {
        "tiktok": settings.tiktok_redirect_uri,
        "instagram": settings.meta_redirect_uri,
        "facebook": settings.meta_redirect_uri,
        "youtube": settings.google_redirect_uri,
    }
    custom = (overrides.get(provider_key) or "").strip()
    if custom:
        return custom
    return f"{settings.public_api_url.rstrip('/')}/connections/oauth/{provider_key}/callback"


def _web_connections_redirect(**params: str) -> RedirectResponse:
    base = get_settings().public_web_url.rstrip("/")
    qs = urlencode({k: v for k, v in params.items() if v})
    return RedirectResponse(url=f"{base}/connections?{qs}", status_code=302)


def _get_or_create_live_row(
    db: Session, *, workspace_id: uuid.UUID, provider_key: str, display_name: str
) -> ConnectionAccount:
    row = (
        db.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == workspace_id,
            ConnectionAccount.provider_key == ProviderKey(provider_key),
            ConnectionAccount.account_ref == LIVE_ACCOUNT_REF,
        )
        .first()
    )
    if row is None:
        row = ConnectionAccount(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            provider_key=ProviderKey(provider_key),
            display_name=display_name,
            account_ref=LIVE_ACCOUNT_REF,
            is_mock=False,
            capabilities=[],
            metadata_json={},
        )
        row.status = ConnectionStatus.connecting
        db.add(row)
        db.flush()
    return row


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


def _action_out(
    db: Session, workspace_id: uuid.UUID, row: ConnectionAccount, result: AdapterResult
) -> ConnectionActionOut:
    spec = PROVIDER_INDEX[row.provider_key.value]
    return ConnectionActionOut(
        ok=result.ok, mode=result.mode, message=result.message, transitions=list(result.transitions),
        connection=_to_out(db, workspace_id, spec, row),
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
            out.append(_to_out(db, workspace.id, spec, None))
        out.extend(_to_out(db, workspace.id, spec, r) for r in provider_rows)
    return out


PLATFORM_SETUP_ROLES = {Role.owner, Role.admin}


@router.put("/{provider_key}/credentials", response_model=ProviderCredentialsOut)
def put_provider_credentials(
    provider_key: str,
    body: ProviderCredentialsIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ProviderCredentialsOut:
    """Save credentials (encrypted). Values are never returned.

    - Creators on Connections: BYOK API keys only (OpenAI, …).
    - Owners/admins in Settings → Networks: VoxLoom platform OAuth apps once per network
      (same pattern as Postiz self-host). Creators still only click Connect.
    """
    workspace, membership = ctx
    if provider_key not in PROVIDER_INDEX:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{provider_key}'")
    if provider_key == "in_app":
        raise HTTPException(status_code=422, detail="In-app does not require credentials")

    is_platform = provider_key in provider_creds.OAUTH_PLATFORM_PROVIDERS
    if is_platform:
        assert_role(membership, PLATFORM_SETUP_ROLES)
        if not provider_creds.PLATFORM_OAUTH_FIELDS.get(provider_key):
            raise HTTPException(status_code=422, detail="This provider does not accept platform OAuth credentials")
    else:
        assert_role(membership, MUTATE_ROLES)
        if not provider_creds.PROVIDER_FIELDS.get(provider_key):
            raise HTTPException(status_code=422, detail="This provider does not accept UI credentials")

    try:
        provider_creds.save_credentials(
            db,
            workspace.id,
            provider_key,
            body.fields or {},
            allow_platform_oauth=is_platform,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    missing = provider_creds.missing_credentials(db, workspace.id, provider_key)
    keys = provider_creds.configured_field_keys(db, workspace.id, provider_key)
    return ProviderCredentialsOut(
        ok=not missing,
        provider_key=provider_key,
        configured_keys=keys,
        missing_credentials=missing,
        live_connect_available=live_adapter_available(provider_key) and not missing,
        message=(
            f"{PROVIDER_INDEX[provider_key].name} ready — creators can Connect now."
            if not missing
            else f"Saved, but still missing: {', '.join(missing)}"
        ),
    )


@router.delete("/{provider_key}/credentials", response_model=ProviderCredentialsOut)
def delete_provider_credentials(
    provider_key: str,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ProviderCredentialsOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    if provider_key not in PROVIDER_INDEX:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{provider_key}'")
    provider_creds.clear_credentials(db, workspace.id, provider_key)
    db.commit()
    missing = provider_creds.missing_credentials(db, workspace.id, provider_key)
    return ProviderCredentialsOut(
        ok=True,
        provider_key=provider_key,
        configured_keys=[],
        missing_credentials=missing,
        live_connect_available=False,
        message=f"{PROVIDER_INDEX[provider_key].name} workspace credentials cleared.",
    )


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
        resolved = provider_creds.resolve_credentials(db, workspace.id, provider_key)
        missing = missing_live_credentials(provider_key, resolved=resolved)
        if missing:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "BLOCKED_EXTERNAL",
                    "provider_key": provider_key,
                    "message": (
                        f"{spec.name} isn’t available to connect on this VoxLoom install yet. "
                        "No connection was created."
                        if provider_key in provider_creds.OAUTH_PLATFORM_PROVIDERS
                        else (
                            f"Live {spec.name} connection is blocked: add your key in Connections first. "
                            "No connection was created."
                        )
                    ),
                    # Omit env var names for social OAuth — creators never configure those in-app.
                    "missing_credentials": (
                        [] if provider_key in provider_creds.OAUTH_PLATFORM_PROVIDERS else missing
                    ),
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
        row = _get_or_create_live_row(
            db, workspace_id=workspace.id, provider_key=provider_key, display_name=spec.name
        )
        row.qa_run_id = body.qa_run_id

        with provider_creds.bind_credentials(resolved):
            if getattr(live_adapter, "requires_oauth", False):
                if provider_key not in OAUTH_PROVIDERS:
                    raise HTTPException(
                        status_code=501,
                        detail={
                            "code": "LIVE_NOT_IMPLEMENTED",
                            "provider_key": provider_key,
                            "message": f"OAuth for {spec.name} is not implemented yet.",
                        },
                    )
                scopes = getattr(live_adapter, "default_scopes", "")
                redirect_uri = _oauth_redirect_uri(provider_key)
                state_row, challenge = create_oauth_state(
                    db,
                    provider_key=provider_key,
                    workspace_id=workspace.id,
                    user_id=membership.user_id,
                    redirect_uri=redirect_uri,
                    scopes=scopes,
                    pkce_mode=pkce_mode_for(provider_key),
                )
                auth_url = build_authorize_url(
                    provider_key,
                    redirect_uri=redirect_uri,
                    state=state_row.state,
                    code_challenge=challenge,
                    scopes=scopes,
                )
                result = live_adapter.connect(spec, LIVE_ACCOUNT_REF, None)
                _apply(row, result, is_connect=True)
                db.commit()
                db.refresh(row)
                out = _action_out(db, workspace.id, row, result)
                out.authorization_url = auth_url
                return out

            result = live_adapter.connect(spec, LIVE_ACCOUNT_REF, None)
            _apply(row, result, is_connect=True)
            db.commit()
            db.refresh(row)
            out = _action_out(db, workspace.id, row, result)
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
    out = _action_out(db, workspace.id, row, result)
    _emit_connection_alert(db, workspace.id, row, event="connected", ok=result.ok, message=result.message)
    return out


@router.get("/oauth/{provider_key}/callback")
def oauth_callback(
    provider_key: str,
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
    error_description: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Provider redirect target. Trust is state-bound (no session cookie required)."""
    if provider_key not in OAUTH_PROVIDERS:
        return _web_connections_redirect(oauth="error", provider=provider_key, reason="unsupported_provider")
    if error:
        reason = (error_description or error)[:200]
        return _web_connections_redirect(oauth="denied", provider=provider_key, reason=reason)
    if not code or not state:
        return _web_connections_redirect(oauth="error", provider=provider_key, reason="missing_code_or_state")

    try:
        oauth_row = consume_oauth_state(db, state, provider_key=provider_key)
    except ValueError as exc:
        return _web_connections_redirect(oauth="error", provider=provider_key, reason=str(exc))

    spec = PROVIDER_INDEX[provider_key]
    adapter = get_live_adapter(provider_key)
    if adapter is None or not hasattr(adapter, "complete_from_tokens"):
        return _web_connections_redirect(oauth="error", provider=provider_key, reason="adapter_missing")

    resolved = provider_creds.resolve_credentials(db, oauth_row.workspace_id, provider_key)
    try:
        with provider_creds.bind_credentials(resolved):
            token_payload = exchange_code(
                provider_key,
                code=code,
                redirect_uri=oauth_row.redirect_uri,
                code_verifier=oauth_row.code_verifier,
            )
            identity = fetch_identity(provider_key, token_payload["access_token"])
    except Exception as exc:  # noqa: BLE001 — surface provider errors to the UI, never leak tokens
        db.commit()  # persist consumed state even on failure (anti-replay)
        return _web_connections_redirect(
            oauth="error", provider=provider_key, reason=str(exc)[:200] or "token_exchange_failed"
        )

    result = adapter.complete_from_tokens(  # type: ignore[attr-defined]
        spec, token_payload=token_payload, user=identity, scopes=oauth_row.scopes
    )
    account_ref = account_ref_for(provider_key, identity, token_payload)
    open_id = str((result.metadata or {}).get("open_id") or "unknown")

    row = (
        db.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == oauth_row.workspace_id,
            ConnectionAccount.provider_key == ProviderKey(provider_key),
            ConnectionAccount.account_ref == account_ref,
        )
        .first()
    )
    if row is None:
        row = (
            db.query(ConnectionAccount)
            .filter(
                ConnectionAccount.workspace_id == oauth_row.workspace_id,
                ConnectionAccount.provider_key == ProviderKey(provider_key),
                ConnectionAccount.account_ref == LIVE_ACCOUNT_REF,
                ConnectionAccount.is_mock.is_(False),
            )
            .first()
        )
    if row is None:
        row = ConnectionAccount(
            id=uuid.uuid4(),
            workspace_id=oauth_row.workspace_id,
            provider_key=ProviderKey(provider_key),
            display_name=spec.name,
            account_ref=account_ref,
            is_mock=False,
            capabilities=[],
            metadata_json={},
        )
        row.status = ConnectionStatus.connecting
        db.add(row)
        db.flush()

    row.account_ref = account_ref
    row.display_name = str((result.metadata or {}).get("display_name") or spec.name)
    row.profile_url = (result.metadata or {}).get("profile_url")
    row.granted_scopes = list((result.metadata or {}).get("granted_scopes") or [])
    _apply(row, result, is_connect=True)

    vault_payload = {
        "provider": provider_key,
        "access_token": token_payload.get("access_token"),
        "refresh_token": token_payload.get("refresh_token"),
        "page_access_token": identity.get("page_access_token"),
        "open_id": open_id,
        "scope": token_payload.get("scope") or oauth_row.scopes,
        "token_type": token_payload.get("token_type", "Bearer"),
        "refresh_expires_in": token_payload.get("refresh_expires_in"),
    }
    if result.ok:
        row.encrypted_token_ref = token_vault.store_secret(db, row.id, vault_payload)
    db.commit()
    db.refresh(row)
    _emit_connection_alert(
        db, oauth_row.workspace_id, row, event="connected", ok=result.ok, message=result.message
    )
    return _web_connections_redirect(
        oauth="success" if result.ok else "error",
        provider=provider_key,
        reason="" if result.ok else (result.last_error or result.message)[:200],
    )


def _oauth_probe(db: Session, row: ConnectionAccount) -> AdapterResult:
    """Live health check using vaulted access token (refresh once on auth failure)."""
    provider_key = row.provider_key.value
    label = PROVIDER_INDEX.get(provider_key).name if provider_key in PROVIDER_INDEX else provider_key
    secret = token_vault.load_secret(db, row.id)
    if not secret or not secret.get("access_token"):
        return AdapterResult(
            ok=False, status=ConnectionStatus.expired, mode=MODE_LIVE,
            message=f"{label} tokens are missing; reconnect.", last_error="missing_tokens",
            transitions=(row.status.value, ConnectionStatus.expired.value),
            metadata={"health_category": "auth_failure"},
        )
    try:
        probe_identity(provider_key, secret["access_token"])
        return AdapterResult(
            ok=True, status=row.status, mode=MODE_LIVE, message=f"{label} session healthy.",
            capabilities=tuple(row.capabilities or ()), verified=True,
            transitions=(row.status.value,), metadata={"health_category": "ok"},
        )
    except Exception:  # noqa: BLE001
        try:
            payload = refresh_token(provider_key, secret)
            secret = {
                **secret,
                "access_token": payload.get("access_token") or secret.get("access_token"),
                "refresh_token": payload.get("refresh_token") or secret.get("refresh_token"),
                "scope": payload.get("scope") or secret.get("scope"),
            }
            row.encrypted_token_ref = token_vault.store_secret(db, row.id, secret)
            from app.providers.oauth_flow import token_expiry_for

            row.expires_at = token_expiry_for(provider_key, payload)
            probe_identity(provider_key, secret["access_token"])
            return AdapterResult(
                ok=True, status=ConnectionStatus.authorized_read_only, mode=MODE_LIVE,
                message=f"{label} token refreshed.",
                capabilities=tuple(row.capabilities or ()), verified=True,
                expires_at=row.expires_at,
                transitions=(row.status.value,), metadata={"health_category": "ok"},
            )
        except Exception as exc:  # noqa: BLE001
            return AdapterResult(
                ok=False, status=ConnectionStatus.expired, mode=MODE_LIVE,
                message=f"{label} refresh failed; reconnect.", last_error=str(exc)[:200],
                transitions=(row.status.value, ConnectionStatus.expired.value),
                metadata={"health_category": "auth_failure"},
            )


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
    resolved = provider_creds.resolve_credentials(db, workspace.id, row.provider_key.value)
    with provider_creds.bind_credentials(resolved):
        if not row.is_mock and row.provider_key.value in OAUTH_PROVIDERS:
            result = _oauth_probe(db, row)
        else:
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
    out = _action_out(db, workspace.id, row, result)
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
    resolved = provider_creds.resolve_credentials(db, workspace.id, row.provider_key.value)
    with provider_creds.bind_credentials(resolved):
        if not row.is_mock and row.provider_key.value in OAUTH_PROVIDERS:
            result = _oauth_probe(db, row)
        else:
            result = _adapter_for(row).refresh(_snapshot(row))
    _apply(row, result)
    db.commit()
    db.refresh(row)
    return _action_out(db, workspace.id, row, result)


@router.post("/{connection_id}/disconnect", response_model=ConnectionActionOut)
def disconnect_connection(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    row = _get_account(db, workspace.id, connection_id)
    resolved = provider_creds.resolve_credentials(db, workspace.id, row.provider_key.value)
    with provider_creds.bind_credentials(resolved):
        if not row.is_mock and row.provider_key.value in OAUTH_PROVIDERS:
            secret = token_vault.load_secret(db, row.id)
            if secret and secret.get("access_token"):
                try:
                    revoke_token(row.provider_key.value, secret["access_token"])
                except Exception:  # noqa: BLE001 — best-effort revoke
                    pass
            token_vault.clear_secret(db, row.id)
        result = _adapter_for(row).disconnect(_snapshot(row))
    _apply(row, result)
    row.profile_url = None
    row.granted_scopes = None
    db.commit()
    db.refresh(row)
    out = _action_out(db, workspace.id, row, result)
    _emit_connection_alert(db, workspace.id, row, event="disconnected", ok=result.ok, message=result.message)
    return out
