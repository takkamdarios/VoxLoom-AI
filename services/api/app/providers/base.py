"""Provider adapter contract + static provider catalog.

Adapters are pure: they receive an :class:`AccountSnapshot` and return an :class:`AdapterResult`
describing the desired next state. They never touch the database and never hold real secrets.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from app.models.connection import ConnectionStatus

MODE_MOCK = "TESTED_MOCK"
MODE_LIVE = "LIVE"


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    name: str
    group: str  # social | intelligence | media | notifications
    mock_capabilities: tuple[str, ...]
    # Environment variables that must ALL be set before a live connect may even be attempted.
    live_env: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class AccountSnapshot:
    provider_key: str
    account_ref: str
    status: ConnectionStatus
    capabilities: tuple[str, ...] = ()
    expires_at: datetime | None = None
    last_verified_at: datetime | None = None
    last_error: str | None = None
    is_mock: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AdapterResult:
    """Full desired state after an operation. `ok` reports whether the *operation* succeeded."""

    ok: bool
    status: ConnectionStatus
    mode: str
    message: str
    capabilities: tuple[str, ...] = ()
    last_error: str | None = None
    expires_at: datetime | None = None
    encrypted_token_ref: str | None = None  # redacted placeholder only
    clear_token: bool = False  # True => drop the stored token reference
    verified: bool = False  # True => stamp last_verified_at
    clear_verified: bool = False  # True => reset last_verified_at (e.g. on disconnect)
    transitions: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class ProviderAdapter(Protocol):
    mode: str

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult: ...

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult: ...

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult: ...

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult: ...


PROVIDERS: tuple[ProviderSpec, ...] = (
    # Social — Ayrshare (operator API key). Creators never enter Client ID/Secret.
    ProviderSpec("tiktok", "TikTok", "social", ("analytics_read", "comments_read", "publish", "schedule"),
                 ("AYRSHARE_API_KEY",),
                 "Connect your TikTok account securely."),
    ProviderSpec("instagram", "Instagram", "social", ("insights_read", "comments_read", "publish", "schedule"),
                 ("AYRSHARE_API_KEY",), "Connect your Instagram account securely."),
    ProviderSpec("facebook", "Facebook", "social", ("page_insights_read", "comments_read", "publish", "schedule"),
                 ("AYRSHARE_API_KEY",), "Connect your Facebook Page securely."),
    ProviderSpec("youtube", "YouTube", "social", ("analytics_read", "comments_read", "publish", "schedule"),
                 ("AYRSHARE_API_KEY",), "Connect your YouTube channel securely."),
    # Intelligence
    ProviderSpec("openai", "OpenAI", "intelligence", ("text_generation", "embeddings"),
                 ("OPENAI_API_KEY",), "Paste your OpenAI API key."),
    ProviderSpec("chatgpt", "ChatGPT", "intelligence", ("assistant_chat",),
                 ("CHATGPT_CLIENT_ID", "CHATGPT_CLIENT_SECRET"), "ChatGPT partner access (when available)."),
    ProviderSpec("local_ai", "Local AI", "intelligence", ("text_generation",),
                 ("LOCAL_AI_BASE_URL",), "Point at your self-hosted model."),
    # Media
    ProviderSpec("runway", "Runway", "media", ("video_generation",), ("RUNWAY_API_KEY",), "Paste your Runway API key."),
    ProviderSpec("ffmpeg", "FFmpeg", "media", ("transcode", "clip"), ("FFMPEG_PATH",), "Local FFmpeg binary on the server."),
    # Notifications
    ProviderSpec("whatsapp", "WhatsApp", "notifications", ("message_send",),
                 ("WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID"),
                 "Operator-configured WhatsApp Business sender; add your phone under Notifications."),
    ProviderSpec("email", "Email", "notifications", ("message_send",),
                 ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"), "SMTP for outbound email."),
    ProviderSpec("in_app", "In-app", "notifications", ("message_send",), (), "Delivered in Alerts when events fire."),
)

PROVIDER_INDEX: dict[str, ProviderSpec] = {p.key: p for p in PROVIDERS}
GROUP_ORDER: tuple[str, ...] = ("social", "intelligence", "media", "notifications")
