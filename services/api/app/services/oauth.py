"""OAuth state + PKCE helpers. Callback trust is state-bound, not session-cookie-bound."""

from __future__ import annotations

import base64
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy.orm import Session

from app.models.oauth import OAuthState

STATE_TTL = timedelta(minutes=15)
CODE_VERIFIER_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"

PkceMode = Literal["hex_s256", "b64url_s256", "none"]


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


def create_oauth_state(
    db: Session,
    *,
    provider_key: str,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    redirect_uri: str,
    scopes: str,
    pkce_mode: PkceMode = "hex_s256",
) -> tuple[OAuthState, str]:
    """Persist a one-time state row; returns (row, code_challenge)."""
    verifier, challenge = generate_pkce(pkce_mode)
    row = OAuthState(
        id=uuid.uuid4(),
        state=secrets.token_urlsafe(32),
        provider_key=provider_key,
        workspace_id=workspace_id,
        user_id=user_id,
        code_verifier=verifier or "none",
        redirect_uri=redirect_uri,
        scopes=scopes,
        expires_at=datetime.now(UTC) + STATE_TTL,
    )
    db.add(row)
    db.flush()
    return row, challenge


def consume_oauth_state(db: Session, state: str, *, provider_key: str) -> OAuthState:
    """Validate and mark state consumed. Raises ValueError on any failure."""
    if not state or len(state) > 128:
        raise ValueError("invalid_state")
    row = db.query(OAuthState).filter(OAuthState.state == state).first()
    if row is None:
        raise ValueError("unknown_state")
    if row.provider_key != provider_key:
        raise ValueError("provider_mismatch")
    if row.consumed_at is not None:
        raise ValueError("state_replay")
    now = datetime.now(UTC)
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if expires < now:
        raise ValueError("state_expired")
    row.consumed_at = now
    db.flush()
    return row
