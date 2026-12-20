"""Maps provider keys to adapters and gates live connects behind real credentials."""

from __future__ import annotations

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
from app.services import provider_creds

_MOCK = MockProviderAdapter()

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


def missing_live_credentials(provider_key: str, resolved: dict[str, str] | None = None) -> list[str]:
    """Names of required credentials still missing (workspace UI bag and/or env)."""
    if resolved is not None:
        missing: list[str] = []
        for name in PROVIDER_INDEX[provider_key].live_env:
            if (resolved.get(name) or "").strip():
                continue
            # aliases
            aliases = {
                "GOOGLE_CLIENT_ID": ("YOUTUBE_CLIENT_ID",),
                "GOOGLE_CLIENT_SECRET": ("YOUTUBE_CLIENT_SECRET",),
                "INSTAGRAM_APP_ID": ("META_APP_ID",),
                "INSTAGRAM_APP_SECRET": ("META_APP_SECRET",),
                "WHATSAPP_ACCESS_TOKEN": ("WHATSAPP_BUSINESS_TOKEN",),
                "SMTP_USERNAME": ("SMTP_USER",),
            }.get(name, ())
            if any((resolved.get(a) or "").strip() for a in aliases):
                continue
            if provider_creds.get_cred(name):
                continue
            missing.append(name)
        return missing
    # Env / request-bound bag only (no DB) — used by unit tests.
    return [name for name in PROVIDER_INDEX[provider_key].live_env if not provider_creds.get_cred(name)]


def live_adapter_available(provider_key: str) -> bool:
    """A live adapter exists in the registry. Says nothing about credentials — see ``live_connect_ready``."""
    return provider_key in _LIVE_ADAPTERS


def live_connect_ready(provider_key: str, resolved: dict[str, str] | None = None) -> bool:
    """Adapter registered AND credentials present.

    Social OAuth providers (TikTok / Instagram / Facebook / YouTube) read OPERATOR env vars only
    (TIKTOK_CLIENT_KEY/SECRET, INSTAGRAM_APP_ID/SECRET or META_APP_ID/SECRET, GOOGLE_* or YOUTUBE_*).
    """
    if not live_adapter_available(provider_key):
        return False
    if provider_creds.is_operator_provider(provider_key):
        return provider_creds.operator_credentials_configured(provider_key)
    return not missing_live_credentials(provider_key, resolved=resolved)
