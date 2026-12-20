"""Legacy native OAuth authorization attempts (superseded by Ayrshare Link Sessions for Connect)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

pytestmark = pytest.mark.skip(
    reason="Native TikTok OAuth Connect path replaced by Ayrshare Link Sessions; attempt lifecycle kept for legacy callbacks only."
)

from app.models.connection import ConnectionAccount, ConnectionStatus, ProviderKey
from app.models.oauth import OAuthAuthorizationAttempt
from app.models.user import Membership, Role
from app.services import token_vault
from app.services.oauth import consume_oauth_state, create_oauth_state, sweep_expired_attempts

CALLBACK = "/connections/oauth/tiktok/callback"


@pytest.fixture(autouse=True)
def _operator_env(monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "test_client_key")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "test_client_secret")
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


def _start(client, auth) -> tuple[dict, str]:
    res = client.post("/connections/tiktok/connect", json={"mode": "live"}, headers=auth)
    assert res.status_code == 200, res.text
    state = parse_qs(urlparse(res.json()["authorization_url"]).query)["state"][0]
    return res.json(), state


def _tiktok_rows(db, workspace_id):
    db.expire_all()
    return (
        db.query(ConnectionAccount)
        .filter(ConnectionAccount.workspace_id == workspace_id, ConnectionAccount.provider_key == ProviderKey.tiktok)
        .all()
    )


def _attempt(db, state) -> OAuthAuthorizationAttempt:
    db.expire_all()
    return db.query(OAuthAuthorizationAttempt).filter_by(state=state).one()


def _mock_tiktok(monkeypatch, open_id="oid-1"):
    monkeypatch.setattr(
        "app.providers.live_tiktok.exchange_code",
        lambda **kw: {
            "access_token": "access-xyz", "refresh_token": "refresh-xyz", "open_id": open_id,
            "expires_in": 7200, "scope": "user.info.basic,video.list", "token_type": "Bearer",
        },
    )
    monkeypatch.setattr(
        "app.providers.live_tiktok.fetch_user_info",
        lambda token: {"open_id": open_id, "display_name": "Creator", "username": "creator"},
    )


def test_attempt_row_records_pending_state(client, auth, db_session):
    body, state = _start(client, auth)
    attempt = _attempt(db_session, state)
    assert attempt.status == "pending" and attempt.result_code is None
    assert attempt.provider_key == "tiktok"
    # TikTok Login Kit Web uses CSRF state only — no PKCE verifier (official web guide).
    assert attempt.code_verifier is None
    assert attempt.credential_config_version and "test_client_secret" not in attempt.credential_config_version
    assert attempt.redirect_uri.endswith("/connections/oauth/tiktok/callback")
    assert str(attempt.connection_account_id) == body["connection"]["id"]
    assert body["connection"]["status"] == "connecting"


def test_consume_is_one_time_and_atomic(db_session, demo_user):
    attempt, _ = create_oauth_state(
        db_session, provider_key="tiktok", workspace_id=demo_user["workspace"].id,
        user_id=demo_user["user"].id, redirect_uri="http://x/cb", scopes="user.info.basic",
    )
    db_session.commit()
    won = consume_oauth_state(db_session, attempt.state, provider_key="tiktok")
    assert won.status == "consumed"
    db_session.commit()
    for _ in range(2):
        with pytest.raises(ValueError, match="state_replay"):
            consume_oauth_state(db_session, attempt.state, provider_key="tiktok")


def test_consume_rejects_wrong_provider_and_unknown(db_session, demo_user):
    attempt, _ = create_oauth_state(
        db_session, provider_key="tiktok", workspace_id=demo_user["workspace"].id,
        user_id=demo_user["user"].id, redirect_uri="http://x/cb", scopes="s",
    )
    db_session.commit()
    with pytest.raises(ValueError, match="provider_mismatch"):
        consume_oauth_state(db_session, attempt.state, provider_key="youtube")
    with pytest.raises(ValueError, match="unknown_state"):
        consume_oauth_state(db_session, "nope", provider_key="tiktok")
    assert _attempt(db_session, attempt.state).status == "pending"  # mismatch did not burn the state


def test_expired_attempt_marked_expired_and_provisional_row_deleted(client, auth, db_session, demo_user):
    _, state = _start(client, auth)
    assert len(_tiktok_rows(db_session, demo_user["workspace"].id)) == 1
    attempt = _attempt(db_session, state)
    attempt.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert res.status_code == 302 and "state_expired" in res.headers["location"]
    attempt = _attempt(db_session, state)
    assert attempt.status == "expired" and attempt.result_code == "state_expired"
    assert _tiktok_rows(db_session, demo_user["workspace"].id) == []


def test_list_sweeps_abandoned_attempts(client, auth, db_session, demo_user):
    _, state = _start(client, auth)
    attempt = _attempt(db_session, state)
    attempt.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    db_session.commit()
    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["id"] is None and listed["tiktok"]["status"] == "disconnected"
    assert _attempt(db_session, state).status == "expired"
    assert sweep_expired_attempts(db_session, demo_user["workspace"].id) == 0


def test_user_cancel_marks_cancelled_and_clears_connecting_row(client, auth, db_session, demo_user):
    _, state = _start(client, auth)
    res = client.get(
        CALLBACK, params={"error": "access_denied", "error_description": "cancelled", "state": state},
        follow_redirects=False,
    )
    assert res.status_code == 302 and "oauth=denied" in res.headers["location"]
    attempt = _attempt(db_session, state)
    assert attempt.status == "cancelled" and attempt.result_code == "access_denied"
    assert _tiktok_rows(db_session, demo_user["workspace"].id) == []
    # The cancelled state cannot be replayed into a success.
    again = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "state_cancelled" in again.headers["location"]


def test_provider_error_marks_failed(client, auth, db_session, demo_user):
    _, state = _start(client, auth)
    res = client.get(CALLBACK, params={"error": "server_error", "state": state}, follow_redirects=False)
    assert "oauth=error" in res.headers["location"]
    attempt = _attempt(db_session, state)
    assert attempt.status == "failed" and attempt.result_code.startswith("provider_error")
    assert _tiktok_rows(db_session, demo_user["workspace"].id) == []


def test_token_exchange_failure_fails_attempt_and_clears_row(client, auth, db_session, demo_user, monkeypatch):
    _, state = _start(client, auth)

    def boom(**kw):
        raise RuntimeError("invalid_grant")

    monkeypatch.setattr("app.providers.live_tiktok.exchange_code", boom)
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "oauth=error" in res.headers["location"]
    attempt = _attempt(db_session, state)
    assert attempt.status == "failed" and attempt.result_code == "token_exchange_failed"
    assert _tiktok_rows(db_session, demo_user["workspace"].id) == []


def test_success_keeps_attempt_consumed_and_links_connection(client, auth, db_session, demo_user, monkeypatch):
    _, state = _start(client, auth)
    _mock_tiktok(monkeypatch)
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "oauth=success" in res.headers["location"]
    attempt = _attempt(db_session, state)
    rows = _tiktok_rows(db_session, demo_user["workspace"].id)
    assert len(rows) == 1 and rows[0].status == ConnectionStatus.authorized_read_only
    assert attempt.status == "consumed" and attempt.result_code == "connected"
    assert attempt.connection_account_id == rows[0].id


def test_membership_revoked_before_callback_blocks_finalize(client, auth, db_session, demo_user, monkeypatch):
    _, state = _start(client, auth)
    _mock_tiktok(monkeypatch)
    db_session.query(Membership).filter_by(
        workspace_id=demo_user["workspace"].id, user_id=demo_user["user"].id
    ).delete()
    db_session.commit()
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "membership_revoked" in res.headers["location"]
    attempt = _attempt(db_session, state)
    assert attempt.status == "failed" and attempt.result_code == "membership_revoked"
    assert _tiktok_rows(db_session, demo_user["workspace"].id) == []


def test_membership_downgraded_to_viewer_blocks_finalize(client, auth, db_session, demo_user, monkeypatch):
    _, state = _start(client, auth)
    _mock_tiktok(monkeypatch)
    m = db_session.query(Membership).filter_by(
        workspace_id=demo_user["workspace"].id, user_id=demo_user["user"].id
    ).one()
    m.role = Role.analyst
    db_session.commit()
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "membership_revoked" in res.headers["location"]


def test_rotated_operator_credentials_invalidate_inflight_attempt(client, auth, db_session, monkeypatch):
    _, state = _start(client, auth)
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "rotated-secret")
    _mock_tiktok(monkeypatch)
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "credential_config_changed" in res.headers["location"]
    assert _attempt(db_session, state).status == "failed"


def _seed_connected(db, workspace_id, open_id="oid-1"):
    row = ConnectionAccount(
        id=uuid.uuid4(), workspace_id=workspace_id, provider_key=ProviderKey.tiktok, display_name="Creator",
        account_ref=f"live:tiktok:{open_id}", is_mock=False, capabilities=["profile_read"], metadata_json={},
    )
    row.status = ConnectionStatus.authorized_read_only
    db.add(row)
    db.flush()
    row.encrypted_token_ref = token_vault.store_secret(db, row.id, {"access_token": "old-token"})
    db.commit()
    return row.id


def test_failed_reconnect_preserves_connected_account(client, auth, db_session, demo_user, monkeypatch):
    existing_id = _seed_connected(db_session, demo_user["workspace"].id)
    body, state = _start(client, auth)
    # No provisional row: the existing account is left exactly as it was.
    assert body["connection"]["id"] == str(existing_id)
    assert body["connection"]["status"] == "authorized_read_only"
    assert len(_tiktok_rows(db_session, demo_user["workspace"].id)) == 1

    monkeypatch.setattr(
        "app.providers.live_tiktok.exchange_code", lambda **kw: (_ for _ in ()).throw(RuntimeError("nope"))
    )
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "oauth=error" in res.headers["location"]
    rows = _tiktok_rows(db_session, demo_user["workspace"].id)
    assert [r.id for r in rows] == [existing_id]
    assert rows[0].status == ConnectionStatus.authorized_read_only
    assert token_vault.load_secret(db_session, existing_id)["access_token"] == "old-token"
    assert _attempt(db_session, state).status == "failed"


def test_cancelled_reconnect_preserves_connected_account(client, auth, db_session, demo_user):
    existing_id = _seed_connected(db_session, demo_user["workspace"].id)
    _, state = _start(client, auth)
    client.get(CALLBACK, params={"error": "access_denied", "state": state}, follow_redirects=False)
    rows = _tiktok_rows(db_session, demo_user["workspace"].id)
    assert [r.id for r in rows] == [existing_id]
    assert rows[0].status == ConnectionStatus.authorized_read_only
    assert _attempt(db_session, state).status == "cancelled"


def test_successful_reconnect_updates_same_account_without_duplicates(
    client, auth, db_session, demo_user, monkeypatch
):
    existing_id = _seed_connected(db_session, demo_user["workspace"].id, "oid-1")
    _, state = _start(client, auth)
    _mock_tiktok(monkeypatch, "oid-1")
    res = client.get(CALLBACK, params={"code": "c", "state": state}, follow_redirects=False)
    assert "oauth=success" in res.headers["location"]
    rows = _tiktok_rows(db_session, demo_user["workspace"].id)
    assert [r.id for r in rows] == [existing_id]
    assert token_vault.load_secret(db_session, existing_id)["access_token"] == "access-xyz"


def test_new_connect_supersedes_older_pending_attempt(client, auth, db_session, demo_user):
    _, first = _start(client, auth)
    _, second = _start(client, auth)
    assert first != second
    assert _attempt(db_session, first).status == "cancelled"
    assert _attempt(db_session, first).result_code == "superseded"
    assert _attempt(db_session, second).status == "pending"
    # Only one provisional row, still owned by the newest attempt.
    assert len(_tiktok_rows(db_session, demo_user["workspace"].id)) == 1
    stale = client.get(CALLBACK, params={"code": "c", "state": first}, follow_redirects=False)
    assert "state_cancelled" in stale.headers["location"]
    assert len(_tiktok_rows(db_session, demo_user["workspace"].id)) == 1
