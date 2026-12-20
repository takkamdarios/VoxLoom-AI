"""Workspace credentials: influencers use one-click OAuth; API keys via UI form."""

from __future__ import annotations

import pytest


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_social_oauth_rejects_ui_client_secrets(client, auth):
    """Creators must not paste TikTok Client Key/Secret in the product UI."""
    res = client.put(
        "/connections/tiktok/credentials",
        json={"fields": {"TIKTOK_CLIENT_KEY": "x", "TIKTOK_CLIENT_SECRET": "y"}},
        headers=auth,
    )
    assert res.status_code == 422
    detail = res.json()["detail"].lower()
    assert "connect" in detail or "secret" in detail or "one-click" in detail


def test_tiktok_connect_when_platform_env_configured(client, auth, monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "platform-client-key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "platform-client-secret")
    from app.config import get_settings

    get_settings.cache_clear()
    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["live_connect_available"] is True
    assert listed["tiktok"]["credential_fields"] == []
    assert listed["tiktok"]["platform_oauth_fields"] == []
    assert listed["tiktok"]["missing_credentials"] == []

    connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["authorization_url"]
    assert "platform-client-secret" not in connect.text
    assert "tiktok.com" in connect.json()["authorization_url"]
    get_settings.cache_clear()


def test_tiktok_connect_blocked_without_secrets_is_creator_safe(client, auth):
    blocked = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert blocked.status_code == 503
    detail = blocked.json()["detail"]
    assert detail["code"] == "BLOCKED_EXTERNAL"
    assert detail["missing_credentials"] == []
    assert "TIKTOK_CLIENT" not in (detail.get("message") or "")


def test_instagram_authorize_uses_business_login(client, auth, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_APP_ID", "990602627938098")
    monkeypatch.setenv("INSTAGRAM_APP_SECRET", "ig-secret")
    from app.config import get_settings

    get_settings.cache_clear()
    connect = client.post("/connections/instagram/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    url = connect.json()["authorization_url"]
    assert url.startswith("https://www.instagram.com/oauth/authorize")
    assert "instagram_business_basic" in url
    assert "ig-secret" not in connect.text
    get_settings.cache_clear()


def test_openai_api_key_from_ui(client, auth, monkeypatch):
    monkeypatch.setattr(
        "app.providers.live_openai.verify_api_key",
        lambda: (True, "OpenAI API key verified.", "ok"),
    )
    saved = client.put(
        "/connections/openai/credentials",
        json={"fields": {"OPENAI_API_KEY": "sk-ui-secret-key-never-echo"}},
        headers=auth,
    )
    assert saved.status_code == 200
    assert "sk-ui-secret" not in saved.text
    connect = client.post("/connections/openai/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["ok"] is True
    assert connect.json()["connection"]["live_usable"] is True
    assert "sk-ui-secret" not in connect.text
