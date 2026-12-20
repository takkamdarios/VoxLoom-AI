"""Publish / validate through Ayrshare for approved content only."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.connection import LIVE_USABLE_STATUSES, ConnectionAccount, ProviderKey
from app.services.ayrshare.client import AyrshareAPIError, get_ayrshare_client
from app.services.ayrshare.platforms import ayrshare_platform, is_ayrshare_social
from app.services.ayrshare.profiles import require_profile_key

logger = logging.getLogger(__name__)


def publish_approved(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    caption: str,
    platforms: list[str],
    media_urls: list[str] | None = None,
    linked_account_ids: dict[str, str] | None = None,
    idempotency_key: str | None = None,
    schedule_date_utc: str | None = None,
    you_tube_options: dict[str, Any] | None = None,
    validate_only: bool = False,
) -> dict[str, Any]:
    """Publish to explicitly listed platforms only (never 'all')."""
    if not platforms:
        raise ValueError("platforms_required")
    for p in platforms:
        if not is_ayrshare_social(p):
            raise ValueError(f"unsupported_platform:{p}")
        # Ensure a live usable connection exists for each target.
        row = (
            db.query(ConnectionAccount)
            .filter(
                ConnectionAccount.workspace_id == workspace_id,
                ConnectionAccount.provider_key == ProviderKey(p),
                ConnectionAccount.is_mock.is_(False),
                ConnectionAccount.status.in_(list(LIVE_USABLE_STATUSES)),
            )
            .first()
        )
        if row is None:
            raise AyrshareAPIError(f"{p}_not_connected")

    # Reject private / localhost media (Ayrshare cannot fetch them).
    for url in media_urls or []:
        lower = url.lower()
        if any(x in lower for x in ("localhost", "127.0.0.1", "0.0.0.0", "10.", "192.168.", "172.16.")):
            raise ValueError("media_url_not_publicly_reachable")

    _, profile_key = require_profile_key(db, workspace_id)
    client = get_ayrshare_client()

    ayr_platforms = [ayrshare_platform(p) for p in platforms]
    payload: dict[str, Any] = {
        "post": caption,
        "platforms": ayr_platforms,
    }
    if media_urls:
        payload["mediaUrls"] = media_urls
    if linked_account_ids:
        payload["linkedAccountIds"] = {
            ayrshare_platform(k): v for k, v in linked_account_ids.items()
        }
    else:
        # Build from connection metadata when available.
        resolved: dict[str, str] = {}
        for p in platforms:
            row = (
                db.query(ConnectionAccount)
                .filter(
                    ConnectionAccount.workspace_id == workspace_id,
                    ConnectionAccount.provider_key == ProviderKey(p),
                    ConnectionAccount.is_mock.is_(False),
                    ConnectionAccount.status.in_(list(LIVE_USABLE_STATUSES)),
                )
                .first()
            )
            lid = (row.metadata_json or {}).get("linked_account_id") if row else None
            if lid:
                resolved[ayrshare_platform(p)] = str(lid)
        if resolved:
            payload["linkedAccountIds"] = resolved
    if idempotency_key:
        payload["idempotencyKey"] = idempotency_key
    if schedule_date_utc:
        payload["scheduleDate"] = schedule_date_utc
    if you_tube_options and "youtube" in platforms:
        payload["youTubeOptions"] = you_tube_options

    validation = client.validate_post(profile_key, payload)
    if validate_only:
        return {"validation": validation, "published": False}

    # Fatal validation errors
    errors = validation.get("errors") or validation.get("fatalErrors") or []
    if errors and str(validation.get("status") or "").lower() == "error":
        raise AyrshareAPIError("post_validation_failed", payload=validation)

    result = client.create_post(profile_key, payload)
    return {
        "validation": validation,
        "published": True,
        "result": result,
        "ayrshare_post_id": result.get("id") or result.get("postIds"),
    }
