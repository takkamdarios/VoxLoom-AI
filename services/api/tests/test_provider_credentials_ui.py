"""Workspace credentials: creators Connect; owners enable platform apps in Settings."""

from __future__ import annotations

import pytest


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_owner_enables_tiktok_platform_app_then_connect(client, auth):
    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["credential_fields"] == []
    assert listed["tiktok"]["platform_oauth_fields"]
    assert listed["tiktok"]["oauth_redirect_uri"]
    assert listed["tiktok"]["live_connect_available"] is False

    saved = client.put(
        "/connections/tiktok/credentials",
        json={"fields": {"TIKTOK_CLIENT_KEY": "platform-client-key", "TIKTOK_CLIENT_SECRET": "platform-client-secret"}},
        headers=auth,
    )
    assert saved.status_code == 200
    assert saved.json()["live_connect_available"] is True
    assert "platform-client-secret" not in saved.text

    connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["authorization_url"]
    assert "tiktok.com" in connect.json()["authorization_url"]
    assert "platform-client-secret" not in connect.text


def test_tiktok_connect_when_platform_env_configured(client, auth, monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "platform-client-key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "platform-client-secret")
    from app.config import get_settings

    get_settings.cache_clear()
    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["live_connect_available"] is True
    assert listed["tiktok"]["missing_credentials"] == []

    connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["authorization_url"]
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
    connect = client.post("/connections/openai/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["ok"] is True
    assert "sk-ui-secret" not in connect.text
