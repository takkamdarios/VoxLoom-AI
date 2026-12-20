"""Maps provider keys to adapters and gates live connects behind real credentials."""

from __future__ import annotations

import os

from app.providers.base import PROVIDER_INDEX, ProviderAdapter, ProviderSpec
from app.providers.live_in_app import InAppLiveAdapter
from app.providers.mock import MockProviderAdapter

_MOCK = MockProviderAdapter()
_IN_APP_LIVE = InAppLiveAdapter()

# Mock adapters cover every catalog key for QA / explicit mode=mock.
_MOCK_ADAPTERS: dict[str, ProviderAdapter] = {key: _MOCK for key in PROVIDER_INDEX}

# Live adapters that can actually complete a Connect without external OAuth apps.
_LIVE_ADAPTERS: dict[str, ProviderAdapter] = {
    "in_app": _IN_APP_LIVE,
}


def get_spec(provider_key: str) -> ProviderSpec | None:
    return PROVIDER_INDEX.get(provider_key)


def get_adapter(provider_key: str) -> ProviderAdapter:
    """Default adapter used by mock mode and by test/refresh/disconnect on mock rows."""
    return _MOCK_ADAPTERS[provider_key]


def get_live_adapter(provider_key: str) -> ProviderAdapter | None:
    return _LIVE_ADAPTERS.get(provider_key)


def missing_live_credentials(provider_key: str) -> list[str]:
    """Names (never values) of required environment variables that are unset or blank."""
    spec = PROVIDER_INDEX[provider_key]
    return [name for name in spec.live_env if not (os.environ.get(name) or "").strip()]


def live_adapter_available(provider_key: str) -> bool:
    return provider_key in _LIVE_ADAPTERS
