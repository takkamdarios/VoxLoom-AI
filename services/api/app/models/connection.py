from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db import Base
from app.types import GUID, JSONType


class ProviderKey(str, enum.Enum):
    tiktok = "tiktok"
    instagram = "instagram"
    facebook = "facebook"
    youtube = "youtube"
    openai = "openai"
    chatgpt = "chatgpt"
    local_ai = "local_ai"
    runway = "runway"
    ffmpeg = "ffmpeg"
    whatsapp = "whatsapp"
    email = "email"
    in_app = "in_app"


class ConnectionStatus(str, enum.Enum):
    """Every state is distinct. Only `verified_write` and `authorized_read_only` mean a *live*
    connector is usable; `mock_authorized` is simulation only and is never production success."""

    disconnected = "disconnected"
    connecting = "connecting"
    mock_authorized = "mock_authorized"
    authorized_read_only = "authorized_read_only"
    verified_write = "verified_write"
    needs_permission = "needs_permission"
    expired = "expired"
    failed = "failed"
    revoked = "revoked"
    unavailable = "unavailable"


# States that denote a working, live (non-mock) connection.
LIVE_USABLE_STATUSES = frozenset({ConnectionStatus.authorized_read_only, ConnectionStatus.verified_write})

# Only redacted placeholders may be stored. Real secrets never belong in this column.
TOKEN_REF_PREFIX = "enc:"


class ConnectionAccount(Base):
    __tablename__ = "connection_accounts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "provider_key", "account_ref", name="uq_connection_account"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_key: Mapped[ProviderKey] = mapped_column(
        Enum(ProviderKey, name="provider_key_enum", native_enum=False, length=32), nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    account_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[ConnectionStatus] = mapped_column(
        Enum(ConnectionStatus, name="connection_status_enum", native_enum=False, length=32),
        nullable=False,
        default=ConnectionStatus.disconnected,
    )
    capabilities: Mapped[list] = mapped_column(JSONType, default=list)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_health_ping_ms: Mapped[int | None] = mapped_column(Integer)
    last_health_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # ok | auth_failure | timeout | rate_limit | network | stale
    last_health_category: Mapped[str | None] = mapped_column(String(32))
    is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    qa_run_id: Mapped[str | None] = mapped_column(String(120))
    # Redacted placeholder only (e.g. "enc:mock:ab12cd34"). Never a real token or secret.
    encrypted_token_ref: Mapped[str | None] = mapped_column(String(255))
    profile_url: Mapped[str | None] = mapped_column(String(512))
    granted_scopes: Mapped[list | None] = mapped_column(JSONType)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @validates("encrypted_token_ref")
    def _validate_token_ref(self, _key: str, value: str | None) -> str | None:
        if value is not None and not value.startswith(TOKEN_REF_PREFIX):
            raise ValueError("encrypted_token_ref must be a redacted 'enc:' reference, never a raw secret")
        return value

    @validates("status")
    def _validate_status(self, _key: str, value: ConnectionStatus) -> ConnectionStatus:
        # Defence in depth: a mock account can never be recorded as a live-usable state.
        # (The router/adapters enforce this too; this only fires once is_mock is already set.)
        if self.is_mock is True and value in LIVE_USABLE_STATUSES:
            raise ValueError("mock connections cannot be authorized_read_only or verified_write")
        return value
