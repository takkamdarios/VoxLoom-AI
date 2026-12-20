"""Operator-level social app credentials (env only); workspace UI is BYOK-only (OpenAI, …)."""

from __future__ import annotations

import pytest

SOCIAL = ("tiktok", "instagram", "facebook", "youtube")
SOCIAL_ENV = (
    "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "INSTAGRAM_APP_ID", "INSTAGRAM_APP_SECRET",
    "META_APP_ID", "META_APP_SECRET", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET",
    "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET",
)


@pytest.fixture(autouse=True)
def _no_operator_env(monkeypatch):
    for name in SOCIAL_ENV:
        monkeypatch.delenv(name, raising=False)
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _listed(client, auth):
    return {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}


def test_social_requires_operator_configuration_when_env_missing(client, auth):
    listed = _listed(client, auth)
    for key in SOCIAL:
        item = listed[key]
        assert item["live_connect_available"] is False
        assert item["availability"] == "operator_configuration_required"
        assert item["live_connect_unavailable_reason"] == "operator_config_required"
        assert item["credential_fields"] == []
        assert item["missing_credentials"] == []  # no env var names for creators
        assert "platform_oauth_fields" not in item


@pytest.mark.parametrize("provider", SOCIAL)
def test_workspace_cannot_save_or_clear_social_app_credentials(client, auth, provider):
    put = client.put(
        f"/connections/{provider}/credentials",
        json={"fields": {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s"}},
        headers=auth,
    )
    assert put.status_code == 403
    assert put.json()["detail"]["code"] == "OPERATOR_CONFIG_ONLY"
    assert client.delete(f"/connections/{provider}/credentials", headers=auth).status_code == 403
    # Still not connectable: nothing was stored.
    assert _listed(client, auth)[provider]["live_connect_available"] is False


def test_legacy_workspace_vault_rows_are_ignored_for_social(client, auth, db_session, demo_user):
    from app.services import provider_creds, token_vault
    from app.models.provider_credential import WorkspaceProviderCredential
    import uuid

    db_session.add(
        WorkspaceProviderCredential(
            id=uuid.uuid4(),
            workspace_id=demo_user["workspace"].id,
            provider_key="tiktok",
            ciphertext=token_vault.seal({"TIKTOK_CLIENT_KEY": "old", "TIKTOK_CLIENT_SECRET": "old"}),
            field_keys=["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"],
        )
    )
    db_session.commit()
    assert provider_creds.resolve_credentials(db_session, demo_user["workspace"].id, "tiktok") == {}
    assert _listed(client, auth)["tiktok"]["live_connect_available"] is False
    blocked = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert blocked.status_code == 503


def test_tiktok_connect_when_operator_env_configured(client, auth, monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "platform-client-key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "platform-client-secret")
    listed = _listed(client, auth)
    assert listed["tiktok"]["live_connect_available"] is True
    assert listed["tiktok"]["availability"] == "available"
    assert listed["tiktok"]["live_connect_unavailable_reason"] is None
    assert listed["tiktok"]["missing_credentials"] == []
    assert listed["tiktok"]["oauth_redirect_uri"]

    connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert "tiktok.com" in connect.json()["authorization_url"]
    assert "platform-client-secret" not in connect.text


def test_meta_env_satisfies_instagram_and_facebook(client, auth, monkeypatch):
    monkeypatch.setenv("META_APP_ID", "123")
    monkeypatch.setenv("META_APP_SECRET", "shh")
    listed = _listed(client, auth)
    assert listed["instagram"]["live_connect_available"] is True
    assert listed["facebook"]["live_connect_available"] is True


def test_tiktok_connect_blocked_without_secrets_is_creator_safe(client, auth):
    blocked = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert blocked.status_code == 503
    detail = blocked.json()["detail"]
    assert detail["code"] == "BLOCKED_EXTERNAL"
    assert detail["reason_code"] == "operator_config_required"
    assert detail["missing_credentials"] == []
    assert "TIKTOK_CLIENT" not in (detail.get("message") or "")


def test_operator_diagnostics_hidden_outside_development(client, auth):
    # The test suite runs with APP_ENV=test.
    assert client.get("/connections/operator/diagnostics", headers=auth).status_code == 404


def test_operator_diagnostics_in_development_is_read_only(client, auth, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "k-secret-value")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "s-secret-value")
    from app.config import get_settings

    get_settings.cache_clear()
    res = client.get("/connections/operator/diagnostics", headers=auth)
    assert res.status_code == 200
    body = res.json()
    tiktok = next(p for p in body["providers"] if p["provider_key"] == "tiktok")
    assert tiktok["configured"] is True and tiktok["configured_via"] == "environment"
    assert tiktok["redirect_uri"].endswith("/connections/oauth/tiktok/callback")
    assert "secret-value" not in res.text
    instagram = next(p for p in body["providers"] if p["provider_key"] == "instagram")
    assert instagram["configured"] is False and "INSTAGRAM_APP_ID" in instagram["missing_env"]


def test_instagram_authorize_uses_business_login(client, auth, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_APP_ID", "990602627938098")
    monkeypatch.setenv("INSTAGRAM_APP_SECRET", "ig-secret")
    connect = client.post("/connections/instagram/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    url = connect.json()["authorization_url"]
    assert url.startswith("https://www.instagram.com/oauth/authorize")
    assert "instagram_business_basic" in url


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
    assert _listed(client, auth)["openai"]["availability"] == "available"
    connect = client.post("/connections/openai/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert connect.json()["ok"] is True
    assert "sk-ui-secret" not in connect.text


def test_whatsapp_is_operator_env_only_not_byok(client, auth, monkeypatch):
    monkeypatch.delenv("WHATSAPP_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("WHATSAPP_PHONE_NUMBER_ID", raising=False)
    item = _listed(client, auth)["whatsapp"]
    assert item["credential_fields"] == []
    assert item["live_connect_available"] is False
    put = client.put(
        "/connections/whatsapp/credentials",
        json={"fields": {"WHATSAPP_ACCESS_TOKEN": "t", "WHATSAPP_PHONE_NUMBER_ID": "p"}},
        headers=auth,
    )
    assert put.status_code == 403


def test_openai_without_key_is_user_configuration_required(client, auth, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    item = _listed(client, auth)["openai"]
    assert item["availability"] == "user_configuration_required"
    assert item["live_connect_unavailable_reason"] == "user_config_required"
    assert item["credential_fields"]
