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
    live_connect_ready,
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
from app.services.ayrshare.client import AyrshareAPIError, AyrshareNotConfiguredError, configured as ayrshare_configured
from app.services.ayrshare.linking import (
    disconnect_platform as ayrshare_disconnect_platform,
    get_session as get_link_session,
    start_link_session,
    sync_platform_account,
    verify_and_sync_session,
)
from app.services.ayrshare.platforms import PLATFORM_CAPABILITIES, is_ayrshare_social
from app.services.ayrshare.profiles import require_profile_key
from app.services.oauth import (
    PROVISIONAL_ACCOUNT_REF,
    cancel_pending_attempt,
    consume_oauth_state,
    create_oauth_state,
    finish_attempt,
    membership_still_allowed,
    release_provisional_connection,
    sweep_expired_attempts,
)
from app.services import provider_creds
from app.services.qa_guards import assert_connection_mocks_allowed
from app.services import token_vault
from app.tenancy import assert_role, workspace_from_header

router = APIRouter(prefix="/connections", tags=["connections"])

MUTATE_ROLES = {Role.owner, Role.admin, Role.editor}
MOCK_ACCOUNT_REF = "mock:default"
LIVE_ACCOUNT_REF = PROVISIONAL_ACCOUNT_REF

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
    # True when the credentials needed to Connect are present (operator env for social; env/BYOK otherwise).
    credentials_configured: bool = False
    # available | operator_configuration_required | user_configuration_required | adapter_unavailable
    availability: str = provider_creds.AVAILABILITY_AVAILABLE
    # operator_config_required | user_config_required | adapter_not_implemented | null
    live_connect_unavailable_reason: str | None = None
    # UI form fields for Configure (BYOK only; never includes secret values). Empty for social OAuth.
    credential_fields: list[dict[str, Any]] = []
    # Redirect URI this install uses for the provider (public info; operators register it with the provider).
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
    # Present when the operator must leave the app to finish provider consent / Ayrshare link.
    authorization_url: str | None = None
    # Local SocialLinkSession id — poll GET /connections/sessions/{id} after popup return.
    link_session_id: uuid.UUID | None = None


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
    configured = live_connect_ready(provider_key, resolved)
    return missing, adapter_ready, configured, configured


def _availability(provider_key: str, adapter_ready: bool, connectable: bool) -> tuple[str, str | None]:
    if connectable:
        return provider_creds.AVAILABILITY_AVAILABLE, None
    if not adapter_ready:
        return provider_creds.AVAILABILITY_ADAPTER_UNAVAILABLE, provider_creds.REASON_ADAPTER_NOT_IMPLEMENTED
    if provider_creds.is_operator_provider(provider_key):
        return (
            provider_creds.AVAILABILITY_OPERATOR_CONFIG_REQUIRED,
            provider_creds.REASON_OPERATOR_CONFIG_REQUIRED,
        )
    return provider_creds.AVAILABILITY_USER_CONFIG_REQUIRED, provider_creds.REASON_USER_CONFIG_REQUIRED


def _to_out(db: Session, workspace_id: uuid.UUID, spec, row: ConnectionAccount | None) -> ConnectionOut:
    missing, adapter_ready, configured, connectable = _setup_flags(db, workspace_id, spec.key)
    fields = provider_creds.field_schema(spec.key)
    availability, unavailable_reason = _availability(spec.key, adapter_ready, connectable)
    # Env var names for operator-level social apps are never sent to creators (see /operator/diagnostics).
    public_missing = [] if provider_creds.is_operator_provider(spec.key) else missing
    # Native OAuth redirect URIs are obsolete for social; Ayrshare Link Sessions replace them.
    redirect = None
    if row is None:
        return ConnectionOut(
            id=None, workspace_id=workspace_id, provider_key=spec.key, group=spec.group, name=spec.name,
            note=spec.note, display_name=spec.name, account_ref=None,
            status=ConnectionStatus.disconnected.value, capabilities=[], last_verified_at=None, last_error=None,
            expires_at=None, is_mock=False, mode=None, live_usable=False, qa_run_id=None,
            has_token_ref=False, missing_credentials=public_missing, live_adapter_ready=adapter_ready,
            live_connect_available=connectable, credentials_configured=configured,
            availability=availability, live_connect_unavailable_reason=unavailable_reason,
            credential_fields=fields,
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
        credentials_configured=configured, credential_fields=fields,
        availability=availability, live_connect_unavailable_reason=unavailable_reason,
        oauth_redirect_uri=redirect, profile_url=row.profile_url or meta.get("profile_url"),
        granted_scopes=list(row.granted_scopes or meta.get("granted_scopes") or []),
        metadata=meta,
        created_at=_utc(row.created_at), updated_at=_utc(row.updated_at),
    )


def _oauth_redirect_uri(provider_key: str) -> str:
    settings = get_settings()
    overrides = {
        "tiktok": settings.tiktok_redirect_uri,
        "instagram": settings.instagram_redirect_uri or settings.meta_redirect_uri,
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
    # Lazily expire abandoned authorizations so no card stays stuck in `connecting`.
    if sweep_expired_attempts(db, workspace.id):
        db.commit()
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


OPERATOR_DIAGNOSTIC_ROLES = {Role.owner, Role.admin}


def _operator_only_error(provider_key: str) -> HTTPException:
    return HTTPException(
        status_code=403,
        detail={
            "code": "OPERATOR_CONFIG_ONLY",
            "provider_key": provider_key,
            "reason_code": provider_creds.REASON_OPERATOR_CONFIG_REQUIRED,
            "message": (
                f"{PROVIDER_INDEX[provider_key].name} app credentials are configured by the VoxLoom operator "
                "(environment / secret manager), not in the workspace."
            ),
        },
    )


class OperatorProviderDiagnostic(BaseModel):
    provider_key: str
    name: str
    configured: bool
    configured_via: str | None  # "environment" | null
    missing_env: list[str]  # env var NAMES only, never values
    redirect_uri: str | None = None
    redirect_uri_https: bool = False
    integration: str = "ayrshare"


class OperatorDiagnosticsOut(BaseModel):
    app_env: str
    providers: list[OperatorProviderDiagnostic]
    ayrshare_enabled: bool
    ayrshare_configured: bool
    ayrshare_link_mode: str
    ayrshare_authenticated: bool | None = None
    ayrshare_message: str | None = None
    public_origin: str | None = None


@router.get("/operator/diagnostics", response_model=OperatorDiagnosticsOut)
def operator_diagnostics(ctx=Depends(workspace_from_header)) -> OperatorDiagnosticsOut:
    """Read-only operator view (Ayrshare + WhatsApp env status). Development only; 404 elsewhere.

    Never returns secret values, and never exists in production deployments.
    """
    _, membership = ctx
    settings = get_settings()
    if settings.app_env != "development":
        raise HTTPException(status_code=404, detail="Not found")
    assert_role(membership, OPERATOR_DIAGNOSTIC_ROLES)
    from app.providers import live_ayrshare

    status = live_ayrshare.operator_status()
    providers: list[OperatorProviderDiagnostic] = []
    for spec in PROVIDERS:
        if not provider_creds.is_operator_provider(spec.key):
            continue
        missing = provider_creds.operator_missing_credentials(spec.key)
        integration = "ayrshare" if is_ayrshare_social(spec.key) else "operator_env"
        providers.append(
            OperatorProviderDiagnostic(
                provider_key=spec.key,
                name=spec.name,
                configured=not missing,
                configured_via="environment" if not missing else None,
                missing_env=missing,
                redirect_uri=None,
                redirect_uri_https=False,
                integration=integration,
            )
        )
    return OperatorDiagnosticsOut(
        app_env=settings.app_env,
        providers=providers,
        ayrshare_enabled=bool(settings.ayrshare_enabled),
        ayrshare_configured=live_ayrshare.credentials_present(),
        ayrshare_link_mode=settings.ayrshare_link_mode,
        ayrshare_authenticated=status.get("authenticated"),
        ayrshare_message=status.get("message"),
        public_origin=(settings.voxloom_public_origin or settings.public_web_url or None),
    )


@router.put("/{provider_key}/credentials", response_model=ProviderCredentialsOut)
def put_provider_credentials(
    provider_key: str,
    body: ProviderCredentialsIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ProviderCredentialsOut:
    """Save BYOK credentials (encrypted, per workspace). Values are never returned.

    Social OAuth app credentials (TikTok / Instagram / Facebook / YouTube) are operator-level
    (env / secret manager) and are rejected here with 403 OPERATOR_CONFIG_ONLY.
    """
    workspace, membership = ctx
    if provider_key not in PROVIDER_INDEX:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{provider_key}'")
    if provider_creds.is_operator_provider(provider_key):
        raise _operator_only_error(provider_key)
    if provider_key == "in_app":
        raise HTTPException(status_code=422, detail="In-app does not require credentials")

    assert_role(membership, MUTATE_ROLES)
    if not provider_creds.PROVIDER_FIELDS.get(provider_key):
        raise HTTPException(status_code=422, detail="This provider does not accept UI credentials")

    try:
        provider_creds.save_credentials(db, workspace.id, provider_key, body.fields or {})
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
    if provider_creds.is_operator_provider(provider_key):
        raise _operator_only_error(provider_key)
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
            operator_level = provider_creds.is_operator_provider(provider_key)
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "BLOCKED_EXTERNAL",
                    "provider_key": provider_key,
                    "reason_code": (
                        provider_creds.REASON_OPERATOR_CONFIG_REQUIRED
                        if operator_level
                        else provider_creds.REASON_USER_CONFIG_REQUIRED
                    ),
                    "message": (
                        f"{spec.name} isn\u2019t available on this VoxLoom. No connection was created."
                        if operator_level
                        else (
                            f"Live {spec.name} connection is blocked: add your key in Connections first. "
                            "No connection was created."
                        )
                    ),
                    # Never expose env var names for operator-level social apps to creators.
                    "missing_credentials": [] if operator_level else missing,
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

        # Centralized social path: Ayrshare Link Sessions (not native OAuth).
        if is_ayrshare_social(provider_key):
            return _connect_via_ayrshare(
                db,
                workspace_id=workspace.id,
                user_id=membership.user_id,
                provider_key=provider_key,
                spec=spec,
                qa_run_id=body.qa_run_id,
            )

        requires_oauth = bool(getattr(live_adapter, "requires_oauth", False))
        if requires_oauth and provider_key not in OAUTH_PROVIDERS:
            raise HTTPException(
                status_code=501,
                detail={
                    "code": "LIVE_NOT_IMPLEMENTED",
                    "provider_key": provider_key,
                    "message": f"OAuth for {spec.name} is not implemented yet.",
                },
            )

        if requires_oauth:
            sweep_expired_attempts(db, workspace.id)
            # Reconnect: an already-recorded live account stays untouched (a failed/cancelled attempt must not
            # downgrade it). Only a first-time connect gets a provisional `connecting` row, which any
            # non-success outcome deletes.
            existing = (
                db.query(ConnectionAccount)
                .filter(
                    ConnectionAccount.workspace_id == workspace.id,
                    ConnectionAccount.provider_key == ProviderKey(provider_key),
                    ConnectionAccount.is_mock.is_(False),
                    ConnectionAccount.account_ref != LIVE_ACCOUNT_REF,
                )
                .order_by(ConnectionAccount.updated_at.desc())
                .first()
            )
            row = existing or _get_or_create_live_row(
                db, workspace_id=workspace.id, provider_key=provider_key, display_name=spec.name
            )
            scopes = getattr(live_adapter, "default_scopes", "")
            redirect_uri = _oauth_redirect_uri(provider_key)
            with provider_creds.bind_credentials(resolved):
                attempt, challenge = create_oauth_state(
                    db,
                    provider_key=provider_key,
                    workspace_id=workspace.id,
                    user_id=membership.user_id,
                    redirect_uri=redirect_uri,
                    scopes=scopes,
                    pkce_mode=pkce_mode_for(provider_key),
                    credential_config_version=provider_creds.credential_config_version(provider_key),
                    connection_account_id=row.id,
                )
                auth_url = build_authorize_url(
                    provider_key,
                    redirect_uri=redirect_uri,
                    state=attempt.state,
                    code_challenge=challenge,
                    scopes=scopes,
                )
                result = live_adapter.connect(spec, LIVE_ACCOUNT_REF, None)
            if existing is None:
                row.qa_run_id = body.qa_run_id
                _apply(row, result, is_connect=True)
            db.commit()
            db.refresh(row)
            out = _action_out(db, workspace.id, row, result)
            out.authorization_url = auth_url
            return out

        row = _get_or_create_live_row(
            db, workspace_id=workspace.id, provider_key=provider_key, display_name=spec.name
        )
        row.qa_run_id = body.qa_run_id
        with provider_creds.bind_credentials(resolved):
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


DENIED_ERRORS = frozenset({"access_denied", "user_cancelled_authorize", "user_denied", "cancelled", "canceled"})


def _connect_via_ayrshare(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    provider_key: str,
    spec,
    qa_run_id: str | None,
) -> ConnectionActionOut:
    """Provision workspace Ayrshare profile (if needed) and open a network-specific Link Session."""
    if not ayrshare_configured():
        raise HTTPException(
            status_code=503,
            detail={
                "code": "BLOCKED_EXTERNAL",
                "provider_key": provider_key,
                "reason_code": provider_creds.REASON_OPERATOR_CONFIG_REQUIRED,
                "message": f"{spec.name} isn’t available on this VoxLoom. No connection was created.",
                "missing_credentials": [],
            },
        )

    existing = (
        db.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == workspace_id,
            ConnectionAccount.provider_key == ProviderKey(provider_key),
            ConnectionAccount.is_mock.is_(False),
            ConnectionAccount.account_ref != LIVE_ACCOUNT_REF,
        )
        .order_by(ConnectionAccount.updated_at.desc())
        .first()
    )
    # Legacy native-OAuth rows cannot be converted — force reconnect messaging via Ayrshare.
    if existing and (existing.metadata_json or {}).get("oauth_provider") and not (
        existing.metadata_json or {}
    ).get("migrated_to_ayrshare"):
        meta = dict(existing.metadata_json or {})
        meta["requires_ayrshare_reconnect"] = True
        existing.metadata_json = meta
        if existing.status in LIVE_USABLE_STATUSES:
            existing.status = ConnectionStatus.needs_permission
            existing.last_error = "Reconnect through the updated social connection flow."

    row = existing or _get_or_create_live_row(
        db, workspace_id=workspace_id, provider_key=provider_key, display_name=spec.name
    )
    if existing is None:
        row.qa_run_id = qa_run_id
        row.is_mock = False
        row.status = ConnectionStatus.connecting
        row.metadata_json = {**(row.metadata_json or {}), "aggregator": "ayrshare"}

    try:
        session = start_link_session(
            db,
            workspace_id=workspace_id,
            user_id=user_id,
            platform=provider_key,
            connection_account_id=row.id,
        )
    except AyrshareNotConfiguredError:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "BLOCKED_EXTERNAL",
                "provider_key": provider_key,
                "reason_code": provider_creds.REASON_OPERATOR_CONFIG_REQUIRED,
                "message": f"{spec.name} isn’t available on this VoxLoom. No connection was created.",
                "missing_credentials": [],
            },
        ) from None
    except AyrshareAPIError as exc:
        if existing is None and row.account_ref == LIVE_ACCOUNT_REF and row.status == ConnectionStatus.connecting:
            db.delete(row)
            db.flush()
        raise HTTPException(
            status_code=502,
            detail={
                "code": "PROVIDER_ERROR",
                "provider_key": provider_key,
                "message": "Unable to start the secure connection. Try again shortly.",
                "reason_code": f"ayrshare:{exc.code}" if exc.code else "ayrshare_error",
            },
        ) from exc

    result = AdapterResult(
        ok=True,
        status=ConnectionStatus.connecting,
        mode=MODE_LIVE,
        message=f"Open the secure link to connect your {spec.name} account.",
        transitions=(ConnectionStatus.connecting.value,),
        metadata={"aggregator": "ayrshare", "link_session_id": str(session.id)},
    )
    if existing is None:
        _apply(row, result, is_connect=True)
    db.commit()
    db.refresh(row)
    out = _action_out(db, workspace_id, row, result)
    out.authorization_url = session.session_url
    out.link_session_id = session.id
    return out


class LinkSessionOut(BaseModel):
    id: uuid.UUID
    platform: str
    status: str
    link_mode: str
    expires_at: datetime | None
    completed_at: datetime | None
    authorization_url: str | None = None
    connection: ConnectionOut | None = None
    message: str


@router.get("/sessions/{session_id}", response_model=LinkSessionOut)
def get_connection_session(
    session_id: uuid.UUID,
    verify: bool = Query(False),
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> LinkSessionOut:
    """Poll a Link Session. Pass verify=true after the popup returns to sync provider state."""
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    session = get_link_session(db, workspace.id, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Link session not found")

    account = None
    message = "Waiting for authorization."
    if verify:
        try:
            session, account = verify_and_sync_session(db, workspace_id=workspace.id, session=session)
            db.commit()
            if account and account.status in LIVE_USABLE_STATUSES:
                message = "Connected."
                _emit_connection_alert(
                    db, workspace.id, account, event="connected", ok=True, message=message
                )
            elif session.status.value == "expired":
                message = "The authorization link expired. Start Connect again."
            else:
                message = "Authorization not finished yet."
        except AyrshareAPIError:
            db.rollback()
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "PROVIDER_ERROR",
                    "message": "Unable to verify the connection right now.",
                },
            ) from None
    else:
        if session.connection_account_id:
            account = (
                db.query(ConnectionAccount)
                .filter(
                    ConnectionAccount.id == session.connection_account_id,
                    ConnectionAccount.workspace_id == workspace.id,
                )
                .first()
            )

    conn_out = None
    if account is not None:
        spec = PROVIDER_INDEX[session.platform]
        conn_out = _to_out(db, workspace.id, spec, account)
    elif session.platform in PROVIDER_INDEX:
        row = (
            db.query(ConnectionAccount)
            .filter(
                ConnectionAccount.workspace_id == workspace.id,
                ConnectionAccount.provider_key == ProviderKey(session.platform),
                ConnectionAccount.is_mock.is_(False),
            )
            .order_by(ConnectionAccount.updated_at.desc())
            .first()
        )
        conn_out = _to_out(db, workspace.id, PROVIDER_INDEX[session.platform], row)

    return LinkSessionOut(
        id=session.id,
        platform=session.platform,
        status=session.status.value,
        link_mode=session.link_mode,
        expires_at=session.expires_at,
        completed_at=session.completed_at,
        authorization_url=session.session_url if session.status.value in {"pending", "opened"} else None,
        connection=conn_out,
        message=message,
    )


@router.post("/{provider_key}/link-session", response_model=ConnectionActionOut)
def create_link_session_endpoint(
    provider_key: str,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    """Explicit Link Session start (same behaviour as live Connect for social networks)."""
    return connect(provider_key, ConnectIn(mode="live"), db, ctx)


@router.post("/{connection_id}/verify", response_model=ConnectionActionOut)
def verify_connection(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    row = _get_account(db, workspace.id, connection_id)
    if not is_ayrshare_social(row.provider_key.value):
        raise HTTPException(status_code=422, detail="Verify is only for social accounts")
    try:
        profile, profile_key = require_profile_key(db, workspace.id)
        account = sync_platform_account(
            db,
            workspace_id=workspace.id,
            platform=row.provider_key.value,
            profile=profile,
            profile_key=profile_key,
            connection_account_id=row.id,
        )
        db.commit()
        db.refresh(row)
    except (AyrshareAPIError, AyrshareNotConfiguredError) as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "PROVIDER_ERROR", "message": "Unable to verify the account."},
        ) from exc
    target = account or row
    ok = target.status in LIVE_USABLE_STATUSES
    result = AdapterResult(
        ok=ok,
        status=target.status,
        mode=MODE_LIVE,
        message="Account verified." if ok else "Account is not linked yet.",
        capabilities=tuple(target.capabilities or ()),
        verified=ok,
        transitions=(target.status.value,),
        metadata={"aggregator": "ayrshare"},
    )
    return _action_out(db, workspace.id, target, result)


@router.post("/{connection_id}/sync", response_model=ConnectionActionOut)
def sync_connection(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    return verify_connection(connection_id, db, ctx)


@router.post("/{connection_id}/reconnect", response_model=ConnectionActionOut)
def reconnect_connection(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> ConnectionActionOut:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    row = _get_account(db, workspace.id, connection_id)
    if not is_ayrshare_social(row.provider_key.value):
        raise HTTPException(status_code=422, detail="Reconnect is only for social accounts")
    return _connect_via_ayrshare(
        db,
        workspace_id=workspace.id,
        user_id=membership.user_id,
        provider_key=row.provider_key.value,
        spec=PROVIDER_INDEX[row.provider_key.value],
        qa_run_id=None,
    )


@router.get("/{connection_id}/capabilities")
def connection_capabilities(
    connection_id: uuid.UUID,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> dict[str, Any]:
    workspace, _membership = ctx
    row = _get_account(db, workspace.id, connection_id)
    caps = list(row.capabilities or [])
    if is_ayrshare_social(row.provider_key.value) and row.status in LIVE_USABLE_STATUSES:
        caps = list(PLATFORM_CAPABILITIES.get(row.provider_key.value, caps))
    return {
        "connection_id": str(row.id),
        "provider_key": row.provider_key.value,
        "capabilities": caps,
        "live_usable": row.status in LIVE_USABLE_STATUSES and not row.is_mock,
        "aggregator": (row.metadata_json or {}).get("aggregator"),
    }


@router.get("/oauth/{provider_key}/callback")
def oauth_callback(
    provider_key: str,
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
    error_description: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Provider redirect target. Trust is state-bound (no session cookie required).

    Every outcome is recorded on the authorization attempt; any non-success outcome releases the provisional
    ``connecting`` row so a card can never stay stuck, and a failed reconnect never touches an existing account.
    """
    if provider_key not in OAUTH_PROVIDERS:
        return _web_connections_redirect(oauth="error", provider=provider_key, reason="unsupported_provider")
    if error:
        reason = (error_description or error)[:200]
        denied = error.strip().lower() in DENIED_ERRORS
        if state:
            cancel_pending_attempt(
                db, state, provider_key=provider_key, denied=denied,
                result_code="access_denied" if denied else f"provider_error:{error.strip()[:40]}",
            )
            db.commit()
        return _web_connections_redirect(
            oauth="denied" if denied else "error", provider=provider_key, reason=reason
        )
    if not code or not state:
        if state:
            cancel_pending_attempt(
                db, state, provider_key=provider_key, denied=False, result_code="missing_code_or_state"
            )
            db.commit()
        return _web_connections_redirect(oauth="error", provider=provider_key, reason="missing_code_or_state")

    try:
        attempt = consume_oauth_state(db, state, provider_key=provider_key)
    except ValueError as exc:
        return _web_connections_redirect(oauth="error", provider=provider_key, reason=str(exc))
    db.commit()  # persist `consumed` now so the state can never be replayed, whatever happens next

    try:
        return _complete_oauth_callback(db, provider_key, attempt, code)
    except Exception:  # noqa: BLE001 — never leave the attempt consumed-without-outcome or a card stuck
        db.rollback()
        finish_attempt(db, attempt, ok=False, result_code="callback_error")
        db.commit()
        return _web_connections_redirect(oauth="error", provider=provider_key, reason="callback_failed")


def _fail_attempt(db: Session, attempt, provider_key: str, result_code: str, reason: str) -> RedirectResponse:
    finish_attempt(db, attempt, ok=False, result_code=result_code)
    db.commit()
    return _web_connections_redirect(oauth="error", provider=provider_key, reason=reason[:200])


def _complete_oauth_callback(db: Session, provider_key: str, attempt, code: str) -> RedirectResponse:
    spec = PROVIDER_INDEX[provider_key]

    # Membership may have been revoked (or downgraded below editor) between Connect and the redirect back.
    if not membership_still_allowed(db, attempt, MUTATE_ROLES):
        return _fail_attempt(db, attempt, provider_key, "membership_revoked", "membership_revoked")

    adapter = get_live_adapter(provider_key)
    if adapter is None or not hasattr(adapter, "complete_from_tokens"):
        return _fail_attempt(db, attempt, provider_key, "adapter_missing", "adapter_missing")

    # Operator-level credentials only (env / secret manager); never workspace-stored.
    resolved = provider_creds.resolve_credentials(db, attempt.workspace_id, provider_key)
    if missing_live_credentials(provider_key, resolved=resolved):
        return _fail_attempt(
            db, attempt, provider_key, provider_creds.REASON_OPERATOR_CONFIG_REQUIRED, "operator_config_required"
        )
    if provider_creds.credential_config_version(provider_key) != attempt.credential_config_version:
        # Operator rotated the app key/secret while the user was on the provider's consent page.
        return _fail_attempt(db, attempt, provider_key, "credential_config_changed", "credential_config_changed")

    try:
        with provider_creds.bind_credentials(resolved):
            token_payload = exchange_code(
                provider_key,
                code=code,
                redirect_uri=attempt.redirect_uri,
                code_verifier=attempt.code_verifier or "",
            )
            identity = fetch_identity(provider_key, token_payload["access_token"])
    except Exception as exc:  # noqa: BLE001 — surface provider errors to the UI, never leak tokens
        return _fail_attempt(
            db, attempt, provider_key, "token_exchange_failed", str(exc)[:200] or "token_exchange_failed"
        )

    # Re-check right before persisting: the exchange is a network round-trip.
    db.expire_all()
    if not membership_still_allowed(db, attempt, MUTATE_ROLES):
        return _fail_attempt(db, attempt, provider_key, "membership_revoked", "membership_revoked")

    result = adapter.complete_from_tokens(  # type: ignore[attr-defined]
        spec, token_payload=token_payload, user=identity, scopes=attempt.scopes
    )
    if not result.ok:
        return _fail_attempt(
            db, attempt, provider_key, "adapter_rejected", result.last_error or result.message
        )
    account_ref = account_ref_for(provider_key, identity, token_payload)
    open_id = str((result.metadata or {}).get("open_id") or "unknown")

    real = (
        db.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == attempt.workspace_id,
            ConnectionAccount.provider_key == ProviderKey(provider_key),
            ConnectionAccount.account_ref == account_ref,
        )
        .first()
    )
    provisional = None
    if attempt.connection_account_id is not None:
        candidate = db.get(ConnectionAccount, attempt.connection_account_id)
        if (
            candidate is not None
            and candidate.workspace_id == attempt.workspace_id
            and candidate.account_ref == LIVE_ACCOUNT_REF
            and not candidate.is_mock
        ):
            provisional = candidate
    if real is not None and provisional is not None and real.id != provisional.id:
        release_provisional_connection(db, attempt)  # the real account wins; drop the placeholder
        provisional = None
    row = real or provisional
    if row is None:
        row = ConnectionAccount(
            id=uuid.uuid4(),
            workspace_id=attempt.workspace_id,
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
        "scope": token_payload.get("scope") or attempt.scopes,
        "token_type": token_payload.get("token_type", "Bearer"),
        "refresh_expires_in": token_payload.get("refresh_expires_in"),
    }
    row.encrypted_token_ref = token_vault.store_secret(db, row.id, vault_payload)
    finish_attempt(db, attempt, ok=True, result_code="connected", connection_account_id=row.id)
    db.commit()
    db.refresh(row)
    _emit_connection_alert(
        db, attempt.workspace_id, row, event="connected", ok=result.ok, message=result.message
    )
    return _web_connections_redirect(oauth="success", provider=provider_key)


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
        if not row.is_mock and is_ayrshare_social(row.provider_key.value):
            try:
                profile, profile_key = require_profile_key(db, workspace.id)
                synced = sync_platform_account(
                    db,
                    workspace_id=workspace.id,
                    platform=row.provider_key.value,
                    profile=profile,
                    profile_key=profile_key,
                    connection_account_id=row.id,
                )
                if synced is not None:
                    db.refresh(synced)
                    row = synced
                result = _adapter_for(row).test(_snapshot(row), body.simulate if body else None)
            except (AyrshareAPIError, AyrshareNotConfiguredError) as exc:
                result = AdapterResult(
                    ok=False,
                    status=row.status,
                    mode=MODE_LIVE,
                    message="Unable to reach the social provider right now.",
                    last_error=str(exc)[:200],
                    transitions=(row.status.value,),
                    metadata={"health_category": "network", "aggregator": "ayrshare"},
                )
        elif not row.is_mock and row.provider_key.value in OAUTH_PROVIDERS and (
            (row.metadata_json or {}).get("aggregator") != "ayrshare"
        ):
            # Legacy native OAuth residual — prefer reconnect via Ayrshare.
            result = AdapterResult(
                ok=False,
                status=ConnectionStatus.needs_permission,
                mode=MODE_LIVE,
                message="Reconnect this account through the updated social connection flow.",
                last_error="requires_ayrshare_reconnect",
                transitions=(row.status.value, ConnectionStatus.needs_permission.value),
                metadata={"health_category": "auth_failure", "requires_ayrshare_reconnect": True},
            )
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
        if not row.is_mock and is_ayrshare_social(row.provider_key.value):
            return verify_connection(connection_id, db, ctx)
        if not row.is_mock and row.provider_key.value in OAUTH_PROVIDERS and (
            (row.metadata_json or {}).get("aggregator") != "ayrshare"
        ):
            result = AdapterResult(
                ok=False,
                status=ConnectionStatus.needs_permission,
                mode=MODE_LIVE,
                message="Reconnect this account through the updated social connection flow.",
                last_error="requires_ayrshare_reconnect",
                transitions=(row.status.value,),
                metadata={"requires_ayrshare_reconnect": True},
            )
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
        if not row.is_mock and is_ayrshare_social(row.provider_key.value):
            try:
                ayrshare_disconnect_platform(
                    db,
                    workspace_id=workspace.id,
                    platform=row.provider_key.value,
                    connection=row,
                )
            except AyrshareAPIError:
                pass  # local disconnect still proceeds
            result = _adapter_for(row).disconnect(_snapshot(row))
        elif not row.is_mock and row.provider_key.value in OAUTH_PROVIDERS:
            secret = token_vault.load_secret(db, row.id)
            if secret and secret.get("access_token"):
                try:
                    revoke_token(row.provider_key.value, secret["access_token"])
                except Exception:  # noqa: BLE001 — best-effort revoke
                    pass
            token_vault.clear_secret(db, row.id)
            result = _adapter_for(row).disconnect(_snapshot(row))
        else:
            result = _adapter_for(row).disconnect(_snapshot(row))
    _apply(row, result)
    row.profile_url = None
    row.granted_scopes = None
    db.commit()
    db.refresh(row)
    out = _action_out(db, workspace.id, row, result)
    _emit_connection_alert(db, workspace.id, row, event="disconnected", ok=result.ok, message=result.message)
    return out
