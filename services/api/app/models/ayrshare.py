"""Ayrshare multi-tenant profile + link-session persistence."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.types import GUID, JSONType


class ProfileProvisioningStatus(str, enum.Enum):
    pending = "pending"
    active = "active"
    failed = "failed"
    orphaned = "orphaned"
    offboarded = "offboarded"


class LinkSessionStatus(str, enum.Enum):
    pending = "pending"
    opened = "opened"
    completed = "completed"
    expired = "expired"
    cancelled = "cancelled"
    failed = "failed"


class SocialConnectionState(str, enum.Enum):
    linked = "linked"
    unlinked = "unlinked"
    restricted = "restricted"
    rate_limited = "rateLimited"
    identity_verification_required = "identityVerificationRequired"
    suspended = "suspended"


class SocialProviderProfile(Base):
    """One Ayrshare user profile per VoxLoom workspace (provisioned on first Connect)."""

    __tablename__ = "social_provider_profiles"
    __table_args__ = (UniqueConstraint("workspace_id", name="uq_social_provider_profile_workspace"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    external_ref_id: Mapped[str | None] = mapped_column(String(128), index=True)
    # Fernet ciphertext of {"profileKey": "..."}; never returned to clients.
    encrypted_profile_key: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    provisioning_status: Mapped[ProfileProvisioningStatus] = mapped_column(
        Enum(ProfileProvisioningStatus, name="profile_provisioning_status_enum", native_enum=False, length=32),
        nullable=False,
        default=ProfileProvisioningStatus.pending,
    )
    last_error: Mapped[str | None] = mapped_column(Text)
    webhook_secret_ciphertext: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SocialLinkSession(Base):
    """Local record of an Ayrshare Link Session for one platform connect attempt."""

    __tablename__ = "social_link_sessions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    initiated_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    provider_profile_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("social_provider_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    external_session_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    link_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="grid")
    status: Mapped[LinkSessionStatus] = mapped_column(
        Enum(LinkSessionStatus, name="link_session_status_enum", native_enum=False, length=32),
        nullable=False,
        default=LinkSessionStatus.pending,
    )
    # Authorization URL is short-lived; store only until expiry for reconnect UX (never log).
    session_url: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    connection_account_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("connection_accounts.id", ondelete="SET NULL"), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AyrshareWebhookEvent(Base):
    """Deduplicated inbound Ayrshare webhook deliveries."""

    __tablename__ = "ayrshare_webhook_events"
    __table_args__ = (UniqueConstraint("hook_id", name="uq_ayrshare_webhook_hook_id"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    hook_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=True
    )
    provider_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("social_provider_profiles.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONType, default=dict)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
