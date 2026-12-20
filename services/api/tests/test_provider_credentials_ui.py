"""Workspace credentials: influencers use one-click OAuth; owners enable platform apps once."""

from __future__ import annotations

import pytest


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_owner_can_save_platform_oauth_and_connect(client, auth):
    """Owner/admin paste TikTok app once → live Connect unlocks (creators never see the form)."""
    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["credential_fields"] == []
    assert listed["tiktok"]["platform_oauth_fields"]
    assert listed["tiktok"]["live_connect_available"] is False

    saved = client.put(
        "/connections/tiktok/credentials",
        json={"fields": {"TIKTOK_CLIENT_KEY": "platform-client-key", "TIKTOK_CLIENT_SECRET": "platform-client-secret"}},
        headers=auth,
    )
    assert saved.status_code == 200
    assert saved.json()["live_connect_available"] is True
    assert "platform-client-secret" not in saved.text

    listed2 = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed2["tiktok"]["live_connect_available"] is True
    assert listed2["tiktok"]["credential_fields"] == []

    connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["authorization_url"]
    assert "platform-client-secret" not in connect.text
    assert "tiktok.com" in connect.json()["authorization_url"]


def test_tiktok_connect_when_platform_env_configured(client, auth, monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "platform-client-key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "platform-client-secret")
    from app.config import get_settings

    get_settings.cache_clear()
    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["live_connect_available"] is True
    assert listed["tiktok"]["credential_fields"] == []

    connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["authorization_url"]
    assert "platform-client-secret" not in connect.text
    get_settings.cache_clear()


def test_instagram_platform_fields_and_authorize_url(client, auth):
    saved = client.put(
        "/connections/instagram/credentials",
        json={"fields": {"INSTAGRAM_APP_ID": "990602627938098", "INSTAGRAM_APP_SECRET": "ig-secret"}},
        headers=auth,
    )
    assert saved.status_code == 200
    assert saved.json()["live_connect_available"] is True

    connect = client.post("/connections/instagram/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    url = connect.json()["authorization_url"]
    assert url.startswith("https://www.instagram.com/oauth/authorize")
    assert "instagram_business_basic" in url
    assert "ig-secret" not in connect.text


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
