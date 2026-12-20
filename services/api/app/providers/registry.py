"""Maps provider keys to adapters and gates live connects behind real credentials."""

from __future__ import annotations

import os

from app.providers.base import PROVIDER_INDEX, ProviderAdapter, ProviderSpec
from app.providers.live_in_app import InAppLiveAdapter
from app.providers.live_meta import FacebookLiveAdapter, InstagramLiveAdapter
from app.providers.live_openai import OpenAILiveAdapter
from app.providers.live_tiktok import TikTokLiveAdapter
from app.providers.live_tools import (
    ChatGPTLiveAdapter,
    EmailLiveAdapter,
    FFmpegLiveAdapter,
    LocalAILiveAdapter,
    RunwayLiveAdapter,
    WhatsAppLiveAdapter,
)
from app.providers.live_youtube import YouTubeLiveAdapter
from app.providers.mock import MockProviderAdapter

_MOCK = MockProviderAdapter()

# Env var aliases so .env.example names still satisfy ProviderSpec.live_env checks.
_ENV_ALIASES: dict[str, tuple[str, ...]] = {
    "GOOGLE_CLIENT_ID": ("YOUTUBE_CLIENT_ID",),
    "GOOGLE_CLIENT_SECRET": ("YOUTUBE_CLIENT_SECRET",),
    "WHATSAPP_ACCESS_TOKEN": ("WHATSAPP_BUSINESS_TOKEN",),
    "SMTP_USERNAME": ("SMTP_USER",),
}

# Mock adapters cover every catalog key for QA / explicit mode=mock.
_MOCK_ADAPTERS: dict[str, ProviderAdapter] = {key: _MOCK for key in PROVIDER_INDEX}

# Live adapters for every catalog provider (honest ChatGPT partner gate included).
_LIVE_ADAPTERS: dict[str, ProviderAdapter] = {
    "tiktok": TikTokLiveAdapter(),
    "instagram": InstagramLiveAdapter(),
    "facebook": FacebookLiveAdapter(),
    "youtube": YouTubeLiveAdapter(),
    "openai": OpenAILiveAdapter(),
    "chatgpt": ChatGPTLiveAdapter(),
    "local_ai": LocalAILiveAdapter(),
    "runway": RunwayLiveAdapter(),
    "ffmpeg": FFmpegLiveAdapter(),
    "whatsapp": WhatsAppLiveAdapter(),
    "email": EmailLiveAdapter(),
    "in_app": InAppLiveAdapter(),
}


def get_spec(provider_key: str) -> ProviderSpec | None:
    return PROVIDER_INDEX.get(provider_key)


def get_adapter(provider_key: str) -> ProviderAdapter:
    """Default adapter used by mock mode and by test/refresh/disconnect on mock rows."""
    return _MOCK_ADAPTERS[provider_key]


def get_live_adapter(provider_key: str) -> ProviderAdapter | None:
    return _LIVE_ADAPTERS.get(provider_key)


def _env_set(name: str) -> bool:
    if (os.environ.get(name) or "").strip():
        return True
    for alias in _ENV_ALIASES.get(name, ()):
        if (os.environ.get(alias) or "").strip():
            return True
    return False


def missing_live_credentials(provider_key: str) -> list[str]:
    """Names (never values) of required environment variables that are unset or blank."""
    spec = PROVIDER_INDEX[provider_key]
    return [name for name in spec.live_env if not _env_set(name)]


def live_adapter_available(provider_key: str) -> bool:
    return provider_key in _LIVE_ADAPTERS
