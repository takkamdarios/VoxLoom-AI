"""Ayrshare webhook signature verification + event persistence."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ayrshare import AyrshareWebhookEvent, SocialProviderProfile
from app.services import token_vault
from app.services.ayrshare.linking import sync_platform_account
from app.services.ayrshare.profiles import open_profile_key

logger = logging.getLogger(__name__)


def generate_webhook_secret() -> str:
    return secrets.token_urlsafe(32)


def seal_webhook_secret(secret: str) -> str:
    return token_vault.seal({"webhookSecret": secret})


def open_webhook_secret(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    data = token_vault.open_sealed(ciphertext)
    value = data.get("webhookSecret")
    return str(value).strip() if value else None


def verify_webhook(raw_body: bytes, headers: dict[str, str], secret: str) -> bool:
    """Verify HMAC-SHA256 over the original raw body (Ayrshare V2 headers)."""
    try:
        payload = json.loads(raw_body.decode("utf-8"))
        timestamp = payload.get("timeStamp")
        if type(timestamp) is not int:
            return False
        header_ts = headers.get("X-Authorization-Timestamp") or headers.get("x-authorization-timestamp")
        if header_ts is None or timestamp != int(header_ts):
            return False
        if abs(time.time() - timestamp) > 300:
            return False
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        sig_header = headers.get("X-Authorization-Content-SHA256-V2") or headers.get(
            "x-authorization-content-sha256-v2", ""
        )
        signatures = [
            part.strip()[3:]
            for part in sig_header.split(",")
            if part.strip().startswith("v1=")
        ]
        return any(hmac.compare_digest(sig, expected) for sig in signatures)
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return False


def ingest_webhook(
    db: Session,
    *,
    profile_reference: str,
    raw_body: bytes,
    headers: dict[str, str],
) -> tuple[bool, str]:
    """Validate, dedupe by hookId, persist, then process. Returns (accepted, reason)."""
    clauses = [SocialProviderProfile.external_ref_id == profile_reference]
    as_id = _as_uuid(profile_reference)
    if as_id is not None:
        clauses.append(SocialProviderProfile.id == as_id)
    profile = db.query(SocialProviderProfile).filter(or_(*clauses)).first()
    if profile is None:
        return False, "unknown_profile"

    secret = open_webhook_secret(profile.webhook_secret_ciphertext)
    if not secret or not verify_webhook(raw_body, headers, secret):
        return False, "invalid_signature"

    try:
        payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return False, "invalid_json"

    hook_id = str(payload.get("hookId") or payload.get("id") or "").strip()
    if not hook_id:
        return False, "missing_hook_id"

    action = str(payload.get("action") or payload.get("type") or "unknown")
    event = AyrshareWebhookEvent(
        id=uuid.uuid4(),
        hook_id=hook_id,
        workspace_id=profile.workspace_id,
        provider_profile_id=profile.id,
        action=action,
        payload=payload,
    )
    db.add(event)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return True, "duplicate"  # already accepted earlier

    _process_event(db, profile, action, payload)
    event.processed_at = datetime.now(UTC)
    db.flush()
    return True, "accepted"


def _process_event(
    db: Session,
    profile: SocialProviderProfile,
    action: str,
    payload: dict[str, Any],
) -> None:
    """Lightweight sync on social link/unlink events; heavy work belongs in workers later."""
    platform = str(payload.get("platform") or payload.get("socialNetwork") or "").lower()
    if action.lower() in {"social", "link", "unlink", "suspended"} and platform:
        profile_key = open_profile_key(profile.encrypted_profile_key)
        if not profile_key:
            return
        try:
            sync_platform_account(
                db,
                workspace_id=profile.workspace_id,
                platform=platform if platform in {"tiktok", "instagram", "facebook", "youtube"} else platform,
                profile=profile,
                profile_key=profile_key,
            )
        except Exception:  # noqa: BLE001
            logger.exception("ayrshare_webhook_sync_failed action=%s platform=%s", action, platform)


def _as_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except (ValueError, TypeError):
        return None
