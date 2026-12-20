from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Cookie, Depends, HTTPException, status
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.user import SessionToken, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: User) -> tuple[str, SessionToken]:
    settings = get_settings()
    raw = new_session_token()
    row = SessionToken(
        user_id=user.id,
        token_hash=hash_token(raw),
        expires_at=datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return raw, row


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _resolve_user(db: Session, raw_token: str | None) -> User:
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    row = (
        db.query(SessionToken)
        .filter(SessionToken.token_hash == hash_token(raw_token), SessionToken.revoked_at.is_(None))
        .first()
    )
    if not row or _as_utc(row.expires_at) < datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    user = db.get(User, row.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")
    return user


def get_current_user(
    db: Session = Depends(get_db),
    voxloom_session: str | None = Cookie(default=None),
) -> User:
    return _resolve_user(db, voxloom_session)


def optional_user(
    db: Session = Depends(get_db),
    voxloom_session: str | None = Cookie(default=None),
) -> User | None:
    if not voxloom_session:
        return None
    try:
        return _resolve_user(db, voxloom_session)
    except HTTPException:
        return None
