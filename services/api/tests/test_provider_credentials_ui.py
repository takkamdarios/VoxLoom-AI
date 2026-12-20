"""Operator-level Ayrshare social config (env only); workspace UI is BYOK-only (OpenAI, …)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

SOCIAL = ("tiktok", "instagram", "facebook", "youtube")
SOCIAL_ENV = ("AYRSHARE_API_KEY",)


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
        assert item["oauth_redirect_uri"] is None


@pytest.mark.parametrize("provider", SOCIAL)
def test_workspace_cannot_save_or_clear_social_app_credentials(client, auth, provider):
    put = client.put(
        f"/connections/{provider}/credentials",
        json={"fields": {"AYRSHARE_API_KEY": "k"}},
        headers=auth,
    )
    assert put.status_code == 403
    assert put.json()["detail"]["code"] == "OPERATOR_CONFIG_ONLY"
    assert client.delete(f"/connections/{provider}/credentials", headers=auth).status_code == 403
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
            ciphertext=token_vault.seal({"AYRSHARE_API_KEY": "old"}),
            field_keys=["AYRSHARE_API_KEY"],
        )
    )
    db_session.commit()
    assert provider_creds.resolve_credentials(db_session, demo_user["workspace"].id, "tiktok") == {}
    assert _listed(client, auth)["tiktok"]["live_connect_available"] is False
    blocked = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert blocked.status_code == 503


def test_tiktok_connect_when_ayrshare_configured(client, auth, monkeypatch):
    monkeypatch.setenv("AYRSHARE_API_KEY", "platform-ayrshare-key")
    from app.config import get_settings

    get_settings.cache_clear()
    listed = _listed(client, auth)
    assert listed["tiktok"]["live_connect_available"] is True
    assert listed["tiktok"]["availability"] == "available"
    assert listed["tiktok"]["live_connect_unavailable_reason"] is None
    assert listed["tiktok"]["missing_credentials"] == []
    assert listed["tiktok"]["oauth_redirect_uri"] is None

    fake_session = MagicMock()
    fake_session.id = __import__("uuid").uuid4()
    fake_session.session_url = "https://profile.ayrshare.com/?session=ayr_ls_x"
    with patch("app.routers.connections.start_link_session", return_value=fake_session):
        connect = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert connect.status_code == 200
    assert "profile.ayrshare.com" in connect.json()["authorization_url"]
    assert "platform-ayrshare-key" not in connect.text
    get_settings.cache_clear()


def test_ayrshare_key_enables_all_social_networks(client, auth, monkeypatch):
    monkeypatch.setenv("AYRSHARE_API_KEY", "shared-key")
    from app.config import get_settings

    get_settings.cache_clear()
    listed = _listed(client, auth)
    for key in SOCIAL:
        assert listed[key]["live_connect_available"] is True
    get_settings.cache_clear()


def test_tiktok_connect_blocked_without_secrets_is_creator_safe(client, auth):
    blocked = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert blocked.status_code == 503
    detail = blocked.json()["detail"]
    assert detail["code"] == "BLOCKED_EXTERNAL"
    assert detail["reason_code"] == "operator_config_required"
    assert detail["missing_credentials"] == []
    assert "AYRSHARE" not in (detail.get("message") or "")


def test_operator_diagnostics_hidden_outside_development(client, auth):
    assert client.get("/connections/operator/diagnostics", headers=auth).status_code == 404


def test_operator_diagnostics_in_development_is_read_only(client, auth, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AYRSHARE_API_KEY", "k-secret-value")
    from app.config import get_settings

    get_settings.cache_clear()
    with patch("app.providers.live_ayrshare.operator_status", return_value={
        "configured": True, "authenticated": False, "message": "ping skipped in test", "link_mode": "grid"
    }):
        res = client.get("/connections/operator/diagnostics", headers=auth)
    assert res.status_code == 200
    body = res.json()
    assert body["ayrshare_configured"] is True
    assert body["ayrshare_link_mode"] == "grid"
    tiktok = next(p for p in body["providers"] if p["provider_key"] == "tiktok")
    assert tiktok["configured"] is True and tiktok["integration"] == "ayrshare"
    assert tiktok["redirect_uri"] is None
    assert "secret-value" not in res.text
    get_settings.cache_clear()
