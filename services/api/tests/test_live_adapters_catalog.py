"""Every catalog provider has a live adapter; OAuth providers return authorize URLs when configured."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest

from app.providers import PROVIDERS, get_live_adapter, live_adapter_available
from app.providers.oauth_flow import OAUTH_PROVIDERS, build_authorize_url, pkce_mode_for
from app.services.oauth import generate_pkce


def test_every_provider_has_live_adapter():
    for spec in PROVIDERS:
        assert live_adapter_available(spec.key) is True
        assert get_live_adapter(spec.key) is not None


@pytest.mark.parametrize("provider", sorted(OAUTH_PROVIDERS))
def test_oauth_authorize_urls(provider, monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "tt-key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "tt-secret")
    monkeypatch.setenv("META_APP_ID", "meta-id")
    monkeypatch.setenv("META_APP_SECRET", "meta-secret")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "google-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "google-secret")
    mode = pkce_mode_for(provider)
    _, challenge = generate_pkce(mode)
    url = build_authorize_url(
        provider,
        redirect_uri=f"http://localhost:8010/connections/oauth/{provider}/callback",
        state="state123",
        code_challenge=challenge,
        scopes=getattr(get_live_adapter(provider), "default_scopes", ""),
    )
    host = urlparse(url).netloc
    if provider == "tiktok":
        assert host == "www.tiktok.com"
    elif provider == "instagram":
        # Instagram API with Instagram Login uses the Instagram OAuth host.
        assert "instagram.com" in host
    elif provider == "facebook":
        assert "facebook.com" in host
    else:
        assert host == "accounts.google.com"
    qs = parse_qs(urlparse(url).query)
    assert qs["state"] == ["state123"]
    assert "meta-secret" not in url and "tt-secret" not in url and "google-secret" not in url
