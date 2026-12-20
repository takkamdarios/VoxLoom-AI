"""Ayrshare operator helpers — no network unless AYRSHARE_API_KEY is set."""

from __future__ import annotations

import pytest

from app.providers import live_ayrshare
from app.providers.base import ProviderAdapter


def _clear(monkeypatch):
    for name in ("AYRSHARE_API_KEY", "AYRSHARE_PRIVATE_KEY", "AYRSHARE_DOMAIN", "AYRSHARE_ENABLED"):
        monkeypatch.delenv(name, raising=False)
    from app.config import get_settings

    get_settings.cache_clear()


def test_adapter_is_provider_adapter():
    assert isinstance(live_ayrshare.AyrshareLiveAdapter(), ProviderAdapter)


def test_unavailable_without_key(monkeypatch):
    _clear(monkeypatch)
    assert live_ayrshare.available() is False
    assert live_ayrshare.credentials_present() is False
    assert live_ayrshare.jwt_ready() is False
    with pytest.raises(live_ayrshare.AyrshareNotEnabledError):
        live_ayrshare.create_profile_jwt_url("profile-1")


def test_available_with_key(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("AYRSHARE_API_KEY", "k")
    from app.config import get_settings

    get_settings.cache_clear()
    assert live_ayrshare.available() is True
    assert live_ayrshare.credentials_present() is True
    # JWT path is deprecated in favour of Link Sessions.
    assert live_ayrshare.jwt_ready() is False


def test_connect_without_key_blocks():
    adapter = live_ayrshare.AyrshareLiveAdapter()
    from app.providers.base import PROVIDER_INDEX

    result = adapter.connect(PROVIDER_INDEX["tiktok"], "live:default")
    # Depends on process env; when key absent → unavailable
    if not live_ayrshare.available():
        assert result.ok is False
        assert result.metadata.get("reason_code") == "operator_config_required"
