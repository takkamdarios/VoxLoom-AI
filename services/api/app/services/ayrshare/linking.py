"""Ayrshare Link Sessions — default hosted grid; Connect mode with Max Pack fallback."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.ayrshare import LinkSessionStatus, SocialLinkSession, SocialProviderProfile
from app.models.connection import ConnectionAccount, ConnectionStatus, ProviderKey
from app.services.ayrshare.client import AyrshareAPIError, get_ayrshare_client
from app.services.ayrshare.platforms import PLATFORM_CAPABILITIES, ayrshare_platform
from app.services.ayrshare.profiles import open_profile_key, require_profile_key
from app.services.oauth import PROVISIONAL_ACCOUNT_REF

logger = logging.getLogger(__name__)

ALLOWED_LINK_HOSTS = frozenset({"profile.ayrshare.com", "app.ayrshare.com"})


def _public_origin() -> str:
    settings = get_settings()
    origin = (settings.voxloom_public_origin or settings.public_web_url or "").rstrip("/")
    return origin


def _return_url() -> str:
    return f"{_public_origin()}/connections?ayrshare=return"


def _validate_link_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_LINK_HOSTS:
        raise AyrshareAPIError("Refusing non-Ayrshare link session URL")
    return url


def start_link_session(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    platform: str,
    language: str = "en",
    connection_account_id: uuid.UUID | None = None,
) -> SocialLinkSession:
    settings = get_settings()
    profile, profile_key = require_profile_key(db, workspace_id)
    client = get_ayrshare_client()
    ayr_platform = ayrshare_platform(platform)
    mode = (settings.ayrshare_link_mode or "grid").strip().lower()
    if mode not in {"grid", "connect"}:
        mode = "grid"

    payload: dict
    if mode == "connect":
        payload = {
            "mode": "connect",
            "network": ayr_platform,
            "origin": _public_origin(),
            "language": language,
        }
    else:
        payload = {
            "mode": "grid",
            "allowedSocial": [ayr_platform],
            "origin": _public_origin(),
            "redirect": _return_url(),
            "language": language,
        }
        if ayr_platform == "instagram":
            # Prefer Instagram Login when the account supports it.
            payload["instagramLinkMethod"] = "instagram"

    try:
        data = client.create_link_session(profile_key, payload)
    except AyrshareAPIError as exc:
        # Code 504: Connect mode requires Max Pack → fall back to hosted grid only.
        if mode == "connect" and exc.code == 504:
            logger.info("ayrshare_connect_mode_unavailable falling_back_to_grid platform=%s", platform)
            payload = {
                "mode": "grid",
                "allowedSocial": [ayr_platform],
                "origin": _public_origin(),
                "redirect": _return_url(),
                "language": language,
            }
            if ayr_platform == "instagram":
                payload["instagramLinkMethod"] = "instagram"
            data = client.create_link_session(profile_key, payload)
            mode = "grid"
        else:
            raise

    session_id = str(data.get("sessionId") or "").strip()
    url = str(data.get("url") or "").strip()
    if not session_id or not url:
        raise AyrshareAPIError("Link session response missing sessionId or url", payload=data)
    url = _validate_link_url(url)

    expires_at = None
    raw_exp = data.get("expiresAt")
    if isinstance(raw_exp, str) and raw_exp:
        try:
            expires_at = datetime.fromisoformat(raw_exp.replace("Z", "+00:00"))
        except ValueError:
            expires_at = None

    row = SocialLinkSession(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        initiated_by=user_id,
        provider_profile_id=profile.id,
        platform=platform,
        external_session_id=session_id,
        link_mode=mode,
        status=LinkSessionStatus.pending,
        session_url=url,
        expires_at=expires_at,
        connection_account_id=connection_account_id,
        metadata_json={"title": data.get("title")},
    )
    db.add(row)
    db.flush()
    return row


def get_session(db: Session, workspace_id: uuid.UUID, session_id: uuid.UUID) -> SocialLinkSession | None:
    return (
        db.query(SocialLinkSession)
        .filter(SocialLinkSession.id == session_id, SocialLinkSession.workspace_id == workspace_id)
        .first()
    )


def verify_and_sync_session(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    session: SocialLinkSession,
) -> tuple[SocialLinkSession, ConnectionAccount | None]:
    """Poll Ayrshare session + user profile; only mark Connected after real account presence."""
    profile = db.query(SocialProviderProfile).filter(SocialProviderProfile.id == session.provider_profile_id).first()
    if profile is None or profile.workspace_id != workspace_id:
        raise AyrshareAPIError("Link session profile mismatch")
    profile_key = open_profile_key(profile.encrypted_profile_key)
    if not profile_key:
        raise AyrshareAPIError("Missing profile key")

    client = get_ayrshare_client()
    remote = client.get_link_session(profile_key, session.external_session_id)
    completed = remote.get("completedNetworks") or remote.get("completed") or []
    ayr_platform = ayrshare_platform(session.platform)
    platform_done = False
    if isinstance(completed, list):
        platform_done = ayr_platform in [str(x).lower() for x in completed]
    elif isinstance(completed, dict):
        platform_done = bool(completed.get(ayr_platform))

    if session.expires_at and session.expires_at < datetime.now(UTC) and not platform_done:
        session.status = LinkSessionStatus.expired
        db.flush()
        return session, None

    if not platform_done:
        session.status = LinkSessionStatus.opened
        db.flush()
        return session, None

    # Session reports completion — verify live account state on the profile.
    account = sync_platform_account(
        db,
        workspace_id=workspace_id,
        platform=session.platform,
        profile=profile,
        profile_key=profile_key,
        connection_account_id=session.connection_account_id,
    )
    session.status = LinkSessionStatus.completed
    session.completed_at = datetime.now(UTC)
    session.session_url = None  # drop one-time URL
    if account is not None:
        session.connection_account_id = account.id
    db.flush()
    return session, account


def sync_platform_account(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    platform: str,
    profile: SocialProviderProfile,
    profile_key: str,
    connection_account_id: uuid.UUID | None = None,
) -> ConnectionAccount | None:
    """Map Ayrshare /user accounts onto ConnectionAccount. Returns None if not linked."""
    client = get_ayrshare_client()
    user = client.get_user(profile_key)
    ayr_platform = ayrshare_platform(platform)

    active = user.get("activeSocialAccounts") or []
    if isinstance(active, list):
        active_set = {str(x).lower() for x in active}
    else:
        active_set = set()

    accounts = user.get("accounts") or []
    display_names = user.get("displayNames") or {}
    match: dict | None = None
    if isinstance(accounts, list):
        for item in accounts:
            if not isinstance(item, dict):
                continue
            plat = str(item.get("platform") or item.get("socialNetwork") or "").lower()
            if plat == ayr_platform:
                match = item
                break

    linked = ayr_platform in active_set or match is not None
    if not linked:
        # Optionally refresh operator health view
        _try_health(client, profile.external_ref_id)
        return _mark_disconnected(db, workspace_id, platform, connection_account_id)

    # Prefer linkedAccountId when present (multi-account).
    linked_account_id = None
    external_account_id = None
    username = None
    display_name = None
    profile_url = None
    avatar_url = None
    if match:
        linked_account_id = match.get("linkedAccountId") or match.get("id")
        external_account_id = match.get("id") or match.get("platformId") or linked_account_id
        username = match.get("username") or match.get("userName") or match.get("name")
        display_name = match.get("displayName") or match.get("name") or username
        profile_url = match.get("profileUrl") or match.get("url")
        avatar_url = match.get("userImage") or match.get("avatar") or match.get("image")
    if isinstance(display_names, dict) and not display_name:
        display_name = display_names.get(ayr_platform) or display_names.get(platform)

    account_ref = f"ayrshare:{ayr_platform}:{linked_account_id or external_account_id or 'primary'}"
    caps = list(PLATFORM_CAPABILITIES.get(platform, ("publish", "analytics_read")))

    row = None
    if connection_account_id:
        row = (
            db.query(ConnectionAccount)
            .filter(
                ConnectionAccount.id == connection_account_id,
                ConnectionAccount.workspace_id == workspace_id,
            )
            .first()
        )
    if row is None:
        row = (
            db.query(ConnectionAccount)
            .filter(
                ConnectionAccount.workspace_id == workspace_id,
                ConnectionAccount.provider_key == ProviderKey(platform),
                ConnectionAccount.is_mock.is_(False),
            )
            .order_by(ConnectionAccount.updated_at.desc())
            .first()
        )
    if row is None:
        row = ConnectionAccount(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            provider_key=ProviderKey(platform),
            display_name=str(display_name or f"{platform.title()} account"),
            account_ref=account_ref,
            is_mock=False,
            capabilities=caps,
            metadata_json={},
            status=ConnectionStatus.connecting,
        )
        db.add(row)

    # Clear provisional connecting row refs
    if row.account_ref == PROVISIONAL_ACCOUNT_REF:
        row.account_ref = account_ref

    row.account_ref = account_ref
    row.display_name = str(display_name or username or row.display_name)
    row.is_mock = False
    row.status = ConnectionStatus.verified_write
    row.capabilities = caps
    row.last_verified_at = datetime.now(UTC)
    row.last_error = None
    row.last_health_category = "ok"
    row.last_health_checked_at = datetime.now(UTC)
    row.profile_url = str(profile_url) if profile_url else row.profile_url
    meta = dict(row.metadata_json or {})
    meta.update(
        {
            "aggregator": "ayrshare",
            "ayrshare_platform": ayr_platform,
            "linked_account_id": str(linked_account_id) if linked_account_id else None,
            "external_account_id": str(external_account_id) if external_account_id else None,
            "username": str(username) if username else None,
            "avatar_url": str(avatar_url) if avatar_url else None,
            "provider_profile_id": str(profile.id),
            "external_ref_id": profile.external_ref_id,
            "legacy_native_oauth": False,
        }
    )
    # Flag legacy native OAuth rows that need reconnection messaging if they had native tokens.
    if meta.get("oauth_provider") and not meta.get("migrated_to_ayrshare"):
        meta["requires_ayrshare_reconnect"] = True
    meta["migrated_to_ayrshare"] = True
    row.metadata_json = meta
    row.encrypted_token_ref = f"enc:ayrshare:{profile.id.hex[:12]}"
    db.flush()
    return row


def _mark_disconnected(
    db: Session,
    workspace_id: uuid.UUID,
    platform: str,
    connection_account_id: uuid.UUID | None,
) -> None:
    q = db.query(ConnectionAccount).filter(
        ConnectionAccount.workspace_id == workspace_id,
        ConnectionAccount.provider_key == ProviderKey(platform),
        ConnectionAccount.is_mock.is_(False),
    )
    if connection_account_id:
        q = q.filter(ConnectionAccount.id == connection_account_id)
    for row in q.all():
        if (row.metadata_json or {}).get("aggregator") == "ayrshare":
            row.status = ConnectionStatus.disconnected
            row.last_error = None
            row.capabilities = []
    db.flush()
    return None


def _try_health(client, ref_id: str | None) -> None:
    if not ref_id:
        return
    try:
        client.get_profiles(ref_id=ref_id, include="state,socialHealth,linkingErrors")
    except AyrshareAPIError:
        logger.debug("ayrshare_health_probe_failed ref=%s", ref_id)


def disconnect_platform(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    platform: str,
    connection: ConnectionAccount,
) -> None:
    profile = (
        db.query(SocialProviderProfile).filter(SocialProviderProfile.workspace_id == workspace_id).first()
    )
    profile_key = open_profile_key(profile.encrypted_profile_key) if profile else None
    meta = dict(connection.metadata_json or {})
    linked_account_id = meta.get("linked_account_id")
    if profile_key:
        client = get_ayrshare_client()
        try:
            client.unlink_social(
                profile_key,
                ayrshare_platform(platform),
                str(linked_account_id) if linked_account_id else None,
            )
        except AyrshareAPIError as exc:
            # Local disconnect still proceeds; surface provider error on the row.
            connection.last_error = str(exc)[:200]
    connection.status = ConnectionStatus.disconnected
    connection.capabilities = []
    connection.last_verified_at = None
    connection.encrypted_token_ref = None
    meta["disconnected_at"] = datetime.now(UTC).isoformat()
    connection.metadata_json = meta
    db.flush()
