from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.types import GUID, JSONType


class AttemptStatus(str, enum.Enum):
    pending = "pending"
    consumed = "consumed"
    expired = "expired"
    failed = "failed"
    cancelled = "cancelled"


class OAuthAuthorizationAttempt(Base):
    """One user-initiated provider authorization. ``state`` is the one-time CSRF token (unique).

    Lifecycle: pending -> consumed (callback accepted) -> failed (finalize error) | stays consumed on success.
    pending -> expired | cancelled | failed (provider error / denial). Terminal states are never re-entered.
    """

    __tablename__ = "oauth_authorization_attempts"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'consumed', 'expired', 'failed', 'cancelled')",
            name="ck_oauth_attempt_status",
        ),
        Index("ix_oauth_authorization_attempts_ws_provider_status", "workspace_id", "provider_key", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider_key: Mapped[str] = mapped_column(String(32), nullable=False)
    # {"scopes": "<raw scope string>", "redirect_uri": "<exact uri sent to the provider>"}
    requested_capabilities: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    # Fingerprint (HMAC, never the secret) of the operator app credentials used to start the attempt.
    credential_config_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    code_verifier: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=AttemptStatus.pending.value)
    result_code: Mapped[str | None] = mapped_column(String(64))
    connection_account_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("connection_accounts.id", ondelete="SET NULL")
    )

    @property
    def scopes(self) -> str:
        return str((self.requested_capabilities or {}).get("scopes") or "")

    @property
    def redirect_uri(self) -> str:
        return str((self.requested_capabilities or {}).get("redirect_uri") or "")


class OAuthState(Base):
    """Legacy table (migration 0006). New flows use :class:`OAuthAuthorizationAttempt`."""

    __tablename__ = "oauth_states"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    state: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    provider_key: Mapped[str] = mapped_column(String(32), nullable=False)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    code_verifier: Mapped[str] = mapped_column(String(128), nullable=False)
    redirect_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    scopes: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConnectionSecret(Base):
    __tablename__ = "connection_secrets"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("connection_accounts.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
