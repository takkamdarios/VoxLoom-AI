"""Maps provider keys to adapters and gates live connects behind real credentials."""

from __future__ import annotations

import os

from app.providers.base import PROVIDER_INDEX, ProviderAdapter, ProviderSpec
from app.providers.mock import MockProviderAdapter

_MOCK = MockProviderAdapter()

# Only the mock adapter exists. No live adapter is implemented, so none is registered:
# a live connect can never claim success.
_ADAPTERS: dict[str, ProviderAdapter] = {key: _MOCK for key in PROVIDER_INDEX}


def get_spec(provider_key: str) -> ProviderSpec | None:
    return PROVIDER_INDEX.get(provider_key)


def get_adapter(provider_key: str) -> ProviderAdapter:
    return _ADAPTERS[provider_key]


def missing_live_credentials(provider_key: str) -> list[str]:
    """Names (never values) of required environment variables that are unset or blank."""
    spec = PROVIDER_INDEX[provider_key]
    return [name for name in spec.live_env if not (os.environ.get(name) or "").strip()]


def live_adapter_available(provider_key: str) -> bool:  # noqa: ARG001
    """No live adapters exist yet; credentials alone never make a live connection."""
    return False
