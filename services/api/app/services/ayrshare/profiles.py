"""Workspace ↔ Ayrshare profile provisioning with concurrency protection."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ayrshare import ProfileProvisioningStatus, SocialProviderProfile
from app.services import token_vault
from app.services.ayrshare.client import (
    AyrshareAPIError,
    AyrshareNotConfiguredError,
    get_ayrshare_client,
)

logger = logging.getLogger(__name__)


def profile_title(workspace_id: uuid.UUID) -> str:
    return f"voxloom-{workspace_id.hex[:16]}"


def seal_profile_key(profile_key: str) -> str:
    return token_vault.seal({"profileKey": profile_key})


def open_profile_key(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    data = token_vault.open_sealed(ciphertext)
    key = data.get("profileKey")
    return str(key).strip() if key else None


def get_workspace_profile(db: Session, workspace_id: uuid.UUID) -> SocialProviderProfile | None:
    return (
        db.query(SocialProviderProfile)
        .filter(SocialProviderProfile.workspace_id == workspace_id)
        .first()
    )


def ensure_workspace_profile(db: Session, workspace_id: uuid.UUID) -> SocialProviderProfile:
    """Return an active profile, creating one at Ayrshare on first Connect.

    Does not create a billable profile at VoxLoom registration — only when called.
    """
    existing = get_workspace_profile(db, workspace_id)
    if existing and existing.provisioning_status == ProfileProvisioningStatus.active:
        if open_profile_key(existing.encrypted_profile_key):
            return existing
        existing.provisioning_status = ProfileProvisioningStatus.failed
        existing.last_error = "profile_key_missing"
        db.flush()

    if existing and existing.provisioning_status == ProfileProvisioningStatus.pending:
        # Another request may be mid-flight; try to reconcile by title before creating again.
        return _provision_or_reconcile(db, existing)

    if existing is None:
        row = SocialProviderProfile(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            title=profile_title(workspace_id),
            provisioning_status=ProfileProvisioningStatus.pending,
            metadata_json={},
        )
        db.add(row)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            existing = get_workspace_profile(db, workspace_id)
            if existing is None:
                raise
            if existing.provisioning_status == ProfileProvisioningStatus.active and open_profile_key(
                existing.encrypted_profile_key
            ):
                return existing
            return _provision_or_reconcile(db, existing)
        return _provision_or_reconcile(db, row)

    return _provision_or_reconcile(db, existing)


def _provision_or_reconcile(db: Session, row: SocialProviderProfile) -> SocialProviderProfile:
    client = get_ayrshare_client()
    title = row.title or profile_title(row.workspace_id)
    try:
        data = client.create_profile(title)
    except AyrshareAPIError as exc:
        # Code 146: title already exists — reconcile via GET /profiles rather than creating a duplicate.
        if exc.code == 146:
            return _reconcile_existing_title(db, row, client, title)
        row.provisioning_status = ProfileProvisioningStatus.failed
        row.last_error = str(exc)[:300]
        db.flush()
        raise
    except AyrshareNotConfiguredError:
        raise

    ref_id = str(data.get("refId") or "").strip()
    profile_key = str(data.get("profileKey") or "").strip()
    if not profile_key:
        row.provisioning_status = ProfileProvisioningStatus.failed
        row.last_error = "profile_key_not_returned"
        db.flush()
        raise AyrshareAPIError("Ayrshare did not return a profile key", payload=data)

    row.external_ref_id = ref_id or row.external_ref_id
    row.encrypted_profile_key = seal_profile_key(profile_key)
    row.provisioning_status = ProfileProvisioningStatus.active
    row.last_error = None
    row.title = str(data.get("title") or title)
    meta = dict(row.metadata_json or {})
    meta["provisioned_at"] = datetime.now(UTC).isoformat()
    row.metadata_json = meta
    db.flush()
    return row


def _reconcile_existing_title(
    db: Session,
    row: SocialProviderProfile,
    client,
    title: str,
) -> SocialProviderProfile:
    """Ambiguous create (title exists): look up by title. Profile key cannot be re-fetched via API."""
    try:
        listing = client.get_profiles()
    except AyrshareAPIError as exc:
        row.provisioning_status = ProfileProvisioningStatus.failed
        row.last_error = f"reconcile_failed:{exc}"[:300]
        db.flush()
        raise

    profiles = listing.get("profiles") if isinstance(listing, dict) else None
    if not isinstance(profiles, list):
        # Some responses return a list at the top level or under different keys.
        profiles = listing if isinstance(listing, list) else []

    match = None
    for item in profiles:
        if not isinstance(item, dict):
            continue
        if str(item.get("title") or "") == title:
            match = item
            break

    if match is None:
        row.provisioning_status = ProfileProvisioningStatus.failed
        row.last_error = "profile_title_exists_but_unrecoverable"
        db.flush()
        raise AyrshareAPIError(
            "Ayrshare profile title already exists and cannot be recovered automatically. "
            "Set the profile key from the Ayrshare dashboard.",
            code=146,
        )

    ref_id = str(match.get("refId") or "").strip()
    # Profile keys are only returned on create or via dashboard — if we don't already have one, fail honestly.
    if not open_profile_key(row.encrypted_profile_key):
        row.external_ref_id = ref_id or row.external_ref_id
        row.provisioning_status = ProfileProvisioningStatus.orphaned
        row.last_error = "profile_key_requires_manual_recovery"
        db.flush()
        raise AyrshareAPIError(
            "Existing Ayrshare profile found but the profile key is not stored. "
            "Recover it from the Ayrshare dashboard.",
            code=146,
            payload=match,
        )

    row.external_ref_id = ref_id or row.external_ref_id
    row.provisioning_status = ProfileProvisioningStatus.active
    row.last_error = None
    db.flush()
    return row


def require_profile_key(db: Session, workspace_id: uuid.UUID) -> tuple[SocialProviderProfile, str]:
    profile = ensure_workspace_profile(db, workspace_id)
    key = open_profile_key(profile.encrypted_profile_key)
    if not key:
        raise AyrshareAPIError("Missing encrypted profile key for workspace")
    return profile, key
