"""Encrypt connector secrets at rest. Never log or return plaintext tokens."""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.connection import TOKEN_REF_PREFIX
from app.models.oauth import ConnectionSecret


def _fernet() -> Fernet:
    # Derive a stable Fernet key from AUTH_SECRET (32 url-safe base64 bytes).
    digest = hashlib.sha256(get_settings().auth_secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def seal(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return _fernet().encrypt(raw).decode("ascii")


def open_sealed(ciphertext: str) -> dict[str, Any]:
    try:
        raw = _fernet().decrypt(ciphertext.encode("ascii"))
    except InvalidToken as exc:
        raise ValueError("invalid token vault ciphertext") from exc
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("token vault payload must be an object")
    return data


def store_secret(db: Session, connection_id: uuid.UUID, payload: dict[str, Any]) -> str:
    """Persist ciphertext and return a redacted enc: reference for connection_accounts."""
    cipher = seal(payload)
    row = db.query(ConnectionSecret).filter(ConnectionSecret.connection_id == connection_id).first()
    if row is None:
        row = ConnectionSecret(id=uuid.uuid4(), connection_id=connection_id, ciphertext=cipher)
        db.add(row)
    else:
        row.ciphertext = cipher
    ref = f"{TOKEN_REF_PREFIX}vault:{connection_id.hex[:12]}"
    return ref


def load_secret(db: Session, connection_id: uuid.UUID) -> dict[str, Any] | None:
    row = db.query(ConnectionSecret).filter(ConnectionSecret.connection_id == connection_id).first()
    if row is None:
        return None
    return open_sealed(row.ciphertext)


def clear_secret(db: Session, connection_id: uuid.UUID) -> None:
    db.query(ConnectionSecret).filter(ConnectionSecret.connection_id == connection_id).delete()
