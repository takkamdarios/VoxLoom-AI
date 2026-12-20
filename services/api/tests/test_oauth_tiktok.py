"""Legacy TikTok native OAuth helpers (Connect now uses Ayrshare). Unit tests for leftover modules."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from app.models.connection import ConnectionAccount, ConnectionStatus
from app.models.oauth import OAuthAuthorizationAttempt
from app.providers import live_adapter_available, missing_live_credentials
from app.providers.live_tiktok import TikTokLiveAdapter, build_authorize_url
from app.services.oauth import consume_oauth_state, create_oauth_state, generate_pkce
from app.services import token_vault


@pytest.fixture(autouse=True)
def _tiktok_creds(monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "test_client_key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "test_client_secret")
    monkeypatch.setenv("AYRSHARE_API_KEY", "test-ayrshare-key")
    monkeypatch.setenv("PUBLIC_API_URL", "http://localhost:8010")
    monkeypatch.setenv("PUBLIC_WEB_URL", "http://localhost:3010")
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_live_adapter_gate_with_credentials():
    assert live_adapter_available("tiktok") is True
    assert missing_live_credentials("tiktok") == []


def test_pkce_s256_hex_challenge():
    verifier, challenge = generate_pkce()
    assert 43 <= len(verifier) <= 128
    assert len(challenge) == 64
    assert all(c in "0123456789abcdef" for c in challenge)


def test_oauth_state_consume_once_and_reject_replay(db_session, demo_user):
    row, challenge = create_oauth_state(
        db_session,
        provider_key="tiktok",
        workspace_id=demo_user["workspace"].id,
        user_id=demo_user["user"].id,
        redirect_uri="http://localhost:8010/connections/oauth/tiktok/callback",
        scopes="user.info.basic",
    )
    db_session.commit()
    assert challenge
    first = consume_oauth_state(db_session, row.state, provider_key="tiktok")
    assert first.id == row.id
    db_session.commit()
    with pytest.raises(ValueError, match="state_replay"):
        consume_oauth_state(db_session, row.state, provider_key="tiktok")


def test_oauth_state_rejects_expired(db_session, demo_user):
    row, _ = create_oauth_state(
        db_session,
        provider_key="tiktok",
        workspace_id=demo_user["workspace"].id,
        user_id=demo_user["user"].id,
        redirect_uri="http://localhost:8010/connections/oauth/tiktok/callback",
        scopes="user.info.basic",
    )
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    with pytest.raises(ValueError, match="state_expired"):
        consume_oauth_state(db_session, row.state, provider_key="tiktok")


@pytest.mark.skip(reason="Connect uses Ayrshare Link Sessions, not native TikTok authorize URLs")
def test_connect_live_returns_authorization_url(client, auth, db_session):
    res = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["authorization_url"]
    assert body["connection"]["status"] == "connecting"
    assert body["connection"]["is_mock"] is False
    assert body["connection"]["live_usable"] is False

    parsed = urlparse(body["authorization_url"])
    assert parsed.netloc == "www.tiktok.com"
    assert parsed.path.rstrip("/") == "/v2/auth/authorize"
    qs = parse_qs(parsed.query)
    assert qs["client_key"] == ["test_client_key"]
    assert qs["response_type"] == ["code"]
    # Login Kit Web: CSRF state only (no PKCE in the official web guide).
    assert "state" in qs and qs["state"][0]
    assert "code_challenge" not in qs and "code_challenge_method" not in qs
    assert db_session.query(OAuthAuthorizationAttempt).filter(OAuthAuthorizationAttempt.state == qs["state"][0]).count() == 1


def test_callback_invalid_state_redirects_to_web(client):
    res = client.get(
        "/connections/oauth/tiktok/callback",
        params={"code": "abc", "state": "nope"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    loc = res.headers["location"]
    assert loc.startswith("http://localhost:3010/connections?")
    assert "oauth=error" in loc
    assert "unknown_state" in loc or "reason=" in loc


def test_callback_denied_redirects(client):
    res = client.get(
        "/connections/oauth/tiktok/callback",
        params={"error": "access_denied", "error_description": "user cancelled"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "oauth=denied" in res.headers["location"]


@pytest.mark.skip(reason="Connect uses Ayrshare Link Sessions, not native TikTok callback exchange")
def test_callback_success_with_mocked_tiktok(client, auth, db_session, demo_user, monkeypatch):
    start = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert start.status_code == 200
    auth_url = start.json()["authorization_url"]
    state = parse_qs(urlparse(auth_url).query)["state"][0]

    monkeypatch.setattr(
        "app.providers.live_tiktok.exchange_code",
        lambda **kwargs: {
            "access_token": "access-xyz",
            "refresh_token": "refresh-xyz",
            "open_id": "oid-123",
            "expires_in": 7200,
            "refresh_expires_in": 86400,
            "scope": "user.info.basic,video.list",
            "token_type": "Bearer",
        },
    )
    monkeypatch.setattr(
        "app.providers.live_tiktok.fetch_user_info",
        lambda token: {
            "open_id": "oid-123",
            "display_name": "Creator One",
            "username": "creator_one",
            "avatar_url": "https://example.com/a.png",
        },
    )

    res = client.get(
        "/connections/oauth/tiktok/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "oauth=success" in res.headers["location"]
    assert "provider=tiktok" in res.headers["location"]

    row = (
        db_session.query(ConnectionAccount)
        .filter(
            ConnectionAccount.workspace_id == demo_user["workspace"].id,
            ConnectionAccount.provider_key == "tiktok",
            ConnectionAccount.is_mock.is_(False),
        )
        .one()
    )
    assert row.status == ConnectionStatus.authorized_read_only
    assert row.account_ref == "live:tiktok:oid-123"
    assert row.display_name == "Creator One"
    assert row.profile_url == "https://www.tiktok.com/@creator_one"
    assert row.encrypted_token_ref and row.encrypted_token_ref.startswith("enc:")
    secret = token_vault.load_secret(db_session, row.id)
    assert secret["access_token"] == "access-xyz"
    assert secret["refresh_token"] == "refresh-xyz"

    # Replay of the same state must fail.
    again = client.get(
        "/connections/oauth/tiktok/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert again.status_code == 302
    assert "oauth=error" in again.headers["location"]
    assert "state_replay" in again.headers["location"]


def test_token_vault_roundtrip(db_session, demo_user):
    import uuid

    from app.models.connection import ConnectionAccount, ProviderKey

    row = ConnectionAccount(
        id=uuid.uuid4(),
        workspace_id=demo_user["workspace"].id,
        provider_key=ProviderKey.tiktok,
        display_name="t",
        account_ref="live:tiktok:x",
        is_mock=False,
        status=ConnectionStatus.connecting,
        capabilities=[],
        metadata_json={},
    )
    db_session.add(row)
    db_session.flush()
    ref = token_vault.store_secret(db_session, row.id, {"access_token": "secret-value", "open_id": "x"})
    db_session.commit()
    assert ref.startswith("enc:vault:")
    loaded = token_vault.load_secret(db_session, row.id)
    assert loaded["access_token"] == "secret-value"


def test_authorize_url_builder_no_secret_leak():
    url = build_authorize_url(
        redirect_uri="https://example.com/cb",
        state="st",
        code_challenge="abc",
        scopes="user.info.basic",
    )
    assert "test_client_secret" not in url
    assert "client_secret" not in url


def test_adapter_complete_from_tokens_capabilities():
    adapter = TikTokLiveAdapter()
    from app.providers.base import PROVIDER_INDEX

    result = adapter.complete_from_tokens(
        PROVIDER_INDEX["tiktok"],
        token_payload={"open_id": "o", "scope": "user.info.basic,video.list", "expires_in": 100},
        user={"open_id": "o", "display_name": "D", "username": "u"},
        scopes="user.info.basic,video.list",
    )
    assert result.ok and result.status == ConnectionStatus.authorized_read_only
    assert "analytics_read" in result.capabilities
    assert result.metadata["profile_url"] == "https://www.tiktok.com/@u"
