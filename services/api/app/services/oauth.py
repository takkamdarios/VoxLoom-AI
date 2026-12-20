"""OAuth authorization attempts + PKCE helpers. Callback trust is state-bound, not session-cookie-bound.

Every Connect click creates one ``oauth_authorization_attempts`` row. ``state`` is a one-time CSRF token
(TikTok web Login Kit relies on it) and is consumed with a single conditional UPDATE so two concurrent
callbacks can never both win. Any non-success terminal outcome (denied / error / expired / superseded)
releases the provisional ``connecting`` ConnectionAccount so nothing is left stuck, while accounts that
were already connected are never touched by a failed reconnect.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.connection import ConnectionAccount, ConnectionStatus
from app.models.oauth import AttemptStatus, ConnectionSecret, OAuthAuthorizationAttempt

STATE_TTL = timedelta(minutes=15)
CODE_VERIFIER_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"

# Placeholder account_ref for the provisional row created when a provider has no live account yet.
# Real accounts are re-keyed to ``live:<provider>:<id>`` once the callback succeeds.
PROVISIONAL_ACCOUNT_REF = "live:default"

PkceMode = Literal["hex_s256", "b64url_s256", "none"]


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def generate_pkce(mode: PkceMode = "hex_s256") -> tuple[str, str]:
    """Return (code_verifier, code_challenge). Challenge encoding depends on provider."""
    if mode == "none":
        return "", ""
    verifier = "".join(secrets.choice(CODE_VERIFIER_CHARS) for _ in range(64))
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    if mode == "b64url_s256":
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    else:
        challenge = digest.hex()
    return verifier, challenge


def _transition(
    db: Session,
    attempt_id: uuid.UUID,
    *,
    from_status: AttemptStatus,
    to_status: AttemptStatus,
    result_code: str | None,
    connection_account_id: uuid.UUID | None = None,
) -> bool:
    """Compare-and-set status change. Returns True only for the caller that won the transition."""
    values: dict = {"status": to_status.value, "result_code": result_code}
    if connection_account_id is not None:
        values["connection_account_id"] = connection_account_id
    res = db.execute(
        update(OAuthAuthorizationAttempt)
        .where(
            OAuthAuthorizationAttempt.id == attempt_id,
            OAuthAuthorizationAttempt.status == from_status.value,
        )
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    db.flush()
    return (res.rowcount or 0) == 1


def create_oauth_state(
    db: Session,
    *,
    provider_key: str,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    redirect_uri: str,
    scopes: str,
    pkce_mode: PkceMode = "hex_s256",
    credential_config_version: str | None = None,
    connection_account_id: uuid.UUID | None = None,
) -> tuple[OAuthAuthorizationAttempt, str]:
    """Persist a pending attempt; returns (attempt, code_challenge).

    Any earlier pending attempt by the same user for the same workspace/provider is cancelled
    ("superseded") so only the newest authorization link can complete.
    """
    from app.services import provider_creds  # local import: avoids a providers <-> services import cycle

    db.execute(
        update(OAuthAuthorizationAttempt)
        .where(
            OAuthAuthorizationAttempt.workspace_id == workspace_id,
            OAuthAuthorizationAttempt.user_id == user_id,
            OAuthAuthorizationAttempt.provider_key == provider_key,
            OAuthAuthorizationAttempt.status == AttemptStatus.pending.value,
        )
        .values(status=AttemptStatus.cancelled.value, result_code="superseded")
        .execution_options(synchronize_session=False)
    )
    verifier, challenge = generate_pkce(pkce_mode)
    attempt = OAuthAuthorizationAttempt(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        user_id=user_id,
        provider_key=provider_key,
        requested_capabilities={"scopes": scopes, "redirect_uri": redirect_uri},
        credential_config_version=credential_config_version
        or provider_creds.credential_config_version(provider_key),
        expires_at=datetime.now(UTC) + STATE_TTL,
        state=secrets.token_urlsafe(32),
        code_verifier=verifier or None,
        status=AttemptStatus.pending.value,
        connection_account_id=connection_account_id,
    )
    db.add(attempt)
    db.flush()
    return attempt, challenge


def _load_by_state(db: Session, state: str) -> OAuthAuthorizationAttempt | None:
    return (
        db.query(OAuthAuthorizationAttempt)
        .populate_existing()
        .filter(OAuthAuthorizationAttempt.state == state)
        .first()
    )


def consume_oauth_state(db: Session, state: str, *, provider_key: str) -> OAuthAuthorizationAttempt:
    """Atomically move pending -> consumed (one winner). Raises ValueError with a result code otherwise.

    A single ``UPDATE ... WHERE state=? AND provider_key=? AND status='pending' AND expires_at > now`` decides
    the winner, so replays and concurrent callbacks cannot both be accepted.
    """
    if not state or len(state) > 128:
        raise ValueError("invalid_state")
    now = datetime.now(UTC)
    res = db.execute(
        update(OAuthAuthorizationAttempt)
        .where(
            OAuthAuthorizationAttempt.state == state,
            OAuthAuthorizationAttempt.provider_key == provider_key,
            OAuthAuthorizationAttempt.status == AttemptStatus.pending.value,
            OAuthAuthorizationAttempt.expires_at > now,
        )
        .values(status=AttemptStatus.consumed.value)
        .execution_options(synchronize_session=False)
    )
    db.flush()
    if (res.rowcount or 0) == 1:
        row = _load_by_state(db, state)
        if row is not None:
            return row

    row = _load_by_state(db, state)
    if row is None:
        raise ValueError("unknown_state")
    if row.provider_key != provider_key:
        raise ValueError("provider_mismatch")
    if row.status == AttemptStatus.pending.value:  # pending but not claimable => expired
        if _transition(
            db, row.id, from_status=AttemptStatus.pending, to_status=AttemptStatus.expired,
            result_code="state_expired",
        ):
            release_provisional_connection(db, row)
        db.commit()
        raise ValueError("state_expired")
    if row.status == AttemptStatus.expired.value:
        raise ValueError("state_expired")
    if row.status == AttemptStatus.cancelled.value:
        raise ValueError("state_cancelled")
    raise ValueError("state_replay")  # consumed / failed: the one-time state was already used


def finish_attempt(
    db: Session,
    attempt: OAuthAuthorizationAttempt,
    *,
    ok: bool,
    result_code: str,
    connection_account_id: uuid.UUID | None = None,
) -> None:
    """Record the outcome of a consumed attempt. Failure => failed + provisional row released."""
    if ok:
        db.execute(
            update(OAuthAuthorizationAttempt)
            .where(OAuthAuthorizationAttempt.id == attempt.id)
            .values(result_code=result_code, connection_account_id=connection_account_id)
            .execution_options(synchronize_session=False)
        )
        db.flush()
        return
    _transition(
        db, attempt.id, from_status=AttemptStatus.consumed, to_status=AttemptStatus.failed,
        result_code=result_code,
    )
    release_provisional_connection(db, attempt)


def cancel_pending_attempt(
    db: Session, state: str, *, provider_key: str, denied: bool, result_code: str
) -> OAuthAuthorizationAttempt | None:
    """Provider redirected back with ``error=...`` (user cancelled / provider failure).

    Marks the still-pending attempt cancelled (denied) or failed and releases its provisional row.
    Unknown / already-terminal states are ignored (returns None).
    """
    if not state or len(state) > 128:
        return None
    row = _load_by_state(db, state)
    if row is None or row.provider_key != provider_key:
        return None
    to_status = AttemptStatus.cancelled if denied else AttemptStatus.failed
    if _transition(
        db, row.id, from_status=AttemptStatus.pending, to_status=to_status, result_code=result_code[:64]
    ):
        release_provisional_connection(db, row)
        return row
    return None


def release_provisional_connection(db: Session, attempt: OAuthAuthorizationAttempt) -> bool:
    """Delete the provisional ``connecting`` row an attempt created (never a connected / real account).

    A previously connected account is only ever referenced, never modified, so a failed reconnect leaves it
    exactly as it was.
    """
    if attempt.connection_account_id is None:
        return False
    row = db.get(ConnectionAccount, attempt.connection_account_id)
    if row is None:
        return False
    if (
        row.is_mock
        or row.account_ref != PROVISIONAL_ACCOUNT_REF
        or row.status != ConnectionStatus.connecting
        or row.encrypted_token_ref
    ):
        return False
    other_pending = (
        db.query(OAuthAuthorizationAttempt.id)
        .filter(
            OAuthAuthorizationAttempt.connection_account_id == row.id,
            OAuthAuthorizationAttempt.status == AttemptStatus.pending.value,
            OAuthAuthorizationAttempt.id != attempt.id,
        )
        .first()
    )
    if other_pending is not None:
        return False
    db.query(ConnectionSecret).filter(ConnectionSecret.connection_id == row.id).delete()
    db.delete(row)
    db.flush()
    return True


def sweep_expired_attempts(db: Session, workspace_id: uuid.UUID) -> int:
    """Expire overdue pending attempts and clear provisional rows nothing can complete any more.

    Cheap and idempotent; called lazily from the connections list/connect endpoints so abandoned
    authorizations (user closed the provider tab) never leave a card stuck in ``connecting``.
    """
    from app.services import provider_creds

    now = datetime.now(UTC)
    changed = 0
    overdue = (
        db.query(OAuthAuthorizationAttempt)
        .filter(
            OAuthAuthorizationAttempt.workspace_id == workspace_id,
            OAuthAuthorizationAttempt.status == AttemptStatus.pending.value,
            OAuthAuthorizationAttempt.expires_at <= now,
        )
        .all()
    )
    for attempt in overdue:
        if _transition(
            db, attempt.id, from_status=AttemptStatus.pending, to_status=AttemptStatus.expired,
            result_code="state_expired",
        ):
            release_provisional_connection(db, attempt)
            changed += 1

    # Orphans (e.g. created before attempts existed): connecting placeholder, no token, no live attempt.
    cutoff = now - STATE_TTL
    orphans = (
        db.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == workspace_id,
            ConnectionAccount.is_mock.is_(False),
            ConnectionAccount.account_ref == PROVISIONAL_ACCOUNT_REF,
            ConnectionAccount.status == ConnectionStatus.connecting,
        )
        .all()
    )
    for row in orphans:
        if row.provider_key.value not in provider_creds.OAUTH_PLATFORM_PROVIDERS or row.encrypted_token_ref:
            continue
        if row.created_at is not None and _aware(row.created_at) > cutoff:
            continue
        pending = (
            db.query(OAuthAuthorizationAttempt.id)
            .filter(
                OAuthAuthorizationAttempt.workspace_id == workspace_id,
                OAuthAuthorizationAttempt.provider_key == row.provider_key.value,
                OAuthAuthorizationAttempt.status == AttemptStatus.pending.value,
            )
            .first()
        )
        if pending is None:
            db.query(ConnectionSecret).filter(ConnectionSecret.connection_id == row.id).delete()
            db.delete(row)
            changed += 1
    if changed:
        db.flush()
    return changed


def membership_still_allowed(db: Session, attempt: OAuthAuthorizationAttempt, roles) -> bool:
    """True when the attempt's user still holds one of ``roles`` in the attempt's workspace."""
    from app.models.user import Membership

    member = (
        db.query(Membership)
        .filter(Membership.workspace_id == attempt.workspace_id, Membership.user_id == attempt.user_id)
        .first()
    )
    return member is not None and member.role in roles


__all__ = [
    "PROVISIONAL_ACCOUNT_REF",
    "STATE_TTL",
    "PkceMode",
    "cancel_pending_attempt",
    "consume_oauth_state",
    "create_oauth_state",
    "finish_attempt",
    "generate_pkce",
    "membership_still_allowed",
    "release_provisional_connection",
    "sweep_expired_attempts",
]
