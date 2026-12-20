import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models.connection import ConnectionAccount, ConnectionStatus
from app.models.user import Membership, Role, User, Workspace
from app.providers import PROVIDERS
from app.security import hash_password

LIVE_USABLE = {"authorized_read_only", "verified_write"}


@pytest.fixture(autouse=True)
def _no_live_credentials(monkeypatch):
    for spec in PROVIDERS:
        for name in spec.live_env:
            monkeypatch.delenv(name, raising=False)


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _connect(client, headers, provider="tiktok", **body):
    payload = {"mode": "mock", **body}
    return client.post(f"/connections/{provider}/connect", json=payload, headers=headers)


def test_list_returns_every_provider_disconnected_by_default(client, auth):
    res = client.get("/connections", headers=auth)
    assert res.status_code == 200
    items = res.json()
    assert {i["provider_key"] for i in items} == {p.key for p in PROVIDERS}
    assert all(i["status"] == "disconnected" and i["id"] is None for i in items)
    assert {i["group"] for i in items} == {"social", "intelligence", "media", "notifications"}


def test_connect_mock_is_mock_authorized_never_verified(client, auth):
    res = _connect(client, auth, mode="mock")
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["mode"] == "TESTED_MOCK"
    assert data["transitions"] == ["connecting", "mock_authorized"]
    conn = data["connection"]
    assert conn["status"] == "mock_authorized"
    assert conn["is_mock"] is True
    assert conn["live_usable"] is False
    assert conn["capabilities"]
    assert conn["last_verified_at"]
    assert conn["has_token_ref"] is True
    assert "encrypted_token_ref" not in conn

    # connect with no body defaults to mock
    assert _connect(client, auth, provider="youtube").json()["connection"]["status"] == "mock_authorized"
    for item in client.get("/connections", headers=auth).json():
        assert item["status"] not in LIVE_USABLE


def test_token_ref_is_redacted_placeholder(client, auth, db_session):
    _connect(client, auth)
    row = db_session.query(ConnectionAccount).one()
    assert row.encrypted_token_ref.startswith("enc:mock:")
    with pytest.raises(ValueError):
        row.encrypted_token_ref = "sk-real-secret"


def test_connect_is_idempotent_per_provider(client, auth, db_session):
    first = _connect(client, auth).json()["connection"]["id"]
    second = _connect(client, auth).json()["connection"]["id"]
    assert first == second
    assert db_session.query(ConnectionAccount).count() == 1


def test_unknown_provider_404(client, auth):
    assert _connect(client, auth, provider="myspace").status_code == 404


def test_test_refresh_disconnect_lifecycle(client, auth):
    conn = _connect(client, auth).json()["connection"]
    cid = conn["id"]

    tested = client.post(f"/connections/{cid}/test", headers=auth).json()
    assert tested["ok"] is True
    assert tested["mode"] == "TESTED_MOCK"
    assert tested["connection"]["status"] == "mock_authorized"
    assert tested["connection"]["has_token_ref"] is True  # a test must not wipe the token ref

    refreshed = client.post(f"/connections/{cid}/refresh", headers=auth).json()
    assert refreshed["ok"] is True
    assert refreshed["connection"]["status"] == "mock_authorized"
    assert refreshed["connection"]["expires_at"] is not None

    gone = client.post(f"/connections/{cid}/disconnect", headers=auth).json()
    assert gone["ok"] is True
    c = gone["connection"]
    assert c["status"] == "disconnected"
    assert c["capabilities"] == []
    assert c["last_verified_at"] is None
    assert c["has_token_ref"] is False

    # Testing / refreshing a disconnected account must fail honestly, not resurrect it.
    for action in ("test", "refresh"):
        res = client.post(f"/connections/{cid}/{action}", headers=auth).json()
        assert res["ok"] is False
        assert res["connection"]["status"] == "disconnected"

    # Reconnect works and reuses the row.
    again = _connect(client, auth).json()["connection"]
    assert again["id"] == cid and again["status"] == "mock_authorized"


def test_expired_is_never_connected_success(client, auth, db_session):
    cid = _connect(client, auth).json()["connection"]["id"]
    row = db_session.get(ConnectionAccount, uuid.UUID(cid))
    row.expires_at = datetime.now(UTC) - timedelta(hours=1)
    db_session.commit()

    res = client.post(f"/connections/{cid}/test", headers=auth).json()
    assert res["ok"] is False
    assert res["connection"]["status"] == "expired"
    assert res["connection"]["live_usable"] is False
    assert res["connection"]["last_error"]

    listed = {i["provider_key"]: i for i in client.get("/connections", headers=auth).json()}
    assert listed["tiktok"]["status"] == "expired"

    ov = client.get("/overview", headers=auth).json()
    assert ov["connection_summary"]["tiktok"] == "expired"

    # Refresh is the only way back, and it lands on mock_authorized — not a live state.
    refreshed = client.post(f"/connections/{cid}/refresh", headers=auth).json()
    assert refreshed["ok"] is True
    assert refreshed["connection"]["status"] == "mock_authorized"


def test_connect_can_simulate_expired_failed_revoked_needs_permission(client, auth):
    for provider, sim, expected in [
        ("tiktok", "expired", "expired"),
        ("instagram", "failed", "failed"),
        ("facebook", "revoked", "revoked"),
        ("youtube", "needs_permission", "needs_permission"),
    ]:
        res = _connect(client, auth, provider=provider, simulate=sim).json()
        assert res["ok"] is False
        assert res["connection"]["status"] == expected
        assert res["connection"]["last_error"]
        assert res["connection"]["live_usable"] is False

    statuses = {i["provider_key"]: i["status"] for i in client.get("/connections", headers=auth).json()}
    assert len({statuses[k] for k in ("tiktok", "instagram", "facebook", "youtube")}) == 4  # all distinct


def test_revoked_cannot_be_refreshed(client, auth):
    cid = _connect(client, auth, simulate="revoked").json()["connection"]["id"]
    res = client.post(f"/connections/{cid}/refresh", headers=auth).json()
    assert res["ok"] is False
    assert res["connection"]["status"] == "revoked"


def test_test_can_simulate_failure(client, auth):
    cid = _connect(client, auth).json()["connection"]["id"]
    res = client.post(f"/connections/{cid}/test", json={"simulate": "failed"}, headers=auth).json()
    assert res["ok"] is False
    assert res["connection"]["status"] == "failed"
    assert "mock" in res["connection"]["last_error"].lower()


def test_workspace_isolation(client, auth, demo_user, db_session):
    cid = _connect(client, auth).json()["connection"]["id"]

    # Second user + workspace
    user = User(
        id=uuid.uuid4(), email="b@example.com", password_hash=hash_password("b-password-123"), display_name="B"
    )
    ws = Workspace(id=uuid.uuid4(), name="B WS", slug="b-ws", timezone="Europe/Brussels", is_demo=False)
    db_session.add_all([user, ws])
    db_session.flush()
    db_session.add(Membership(id=uuid.uuid4(), workspace_id=ws.id, user_id=user.id, role=Role.owner))
    db_session.commit()

    client.post("/auth/login", json={"email": "b@example.com", "password": "b-password-123"})
    other = {"X-Workspace-Id": str(ws.id)}

    items = client.get("/connections", headers=other).json()
    assert all(i["status"] == "disconnected" and i["id"] is None for i in items)
    assert client.get("/overview", headers=other).json()["connection_summary"]["tiktok"] == "disconnected"

    for action in ("test", "refresh", "disconnect"):
        assert client.post(f"/connections/{cid}/{action}", headers=other).status_code == 404

    # B cannot read or act on A's workspace at all.
    assert client.get("/connections", headers=auth).status_code == 403

    # Same provider connects independently in B.
    b = _connect(client, other).json()["connection"]
    assert b["id"] != cid
    # ...and A's row is untouched.
    client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert db_session.get(ConnectionAccount, uuid.UUID(cid)).status == ConnectionStatus.mock_authorized


def test_live_without_credentials_is_blocked_external(client, auth, db_session):
    res = _connect(client, auth, mode="live")
    assert res.status_code == 503
    detail = res.json()["detail"]
    assert detail["code"] == "BLOCKED_EXTERNAL"
    assert detail["provider_key"] == "tiktok"
    # Social app credentials are operator-level: creators get a reason code, never env var names.
    assert detail["reason_code"] == "operator_config_required"
    assert detail["missing_credentials"] == []
    assert "TIKTOK_CLIENT" not in detail["message"]
    assert db_session.query(ConnectionAccount).count() == 0  # nothing created, nothing claimed


def test_live_openai_with_bad_key_never_claims_success(client, auth, monkeypatch, db_session):
    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder-not-a-real-key")

    def _boom(*_a, **_k):
        raise RuntimeError("network blocked in test")

    monkeypatch.setattr("app.providers.live_openai.httpx.Client", _boom)
    # Patch verify to avoid real network: simulate auth failure without echoing the key.
    monkeypatch.setattr(
        "app.providers.live_openai.verify_api_key",
        lambda: (False, "OpenAI rejected the API key.", "auth_failure"),
    )
    res = _connect(client, auth, provider="openai", mode="live")
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is False
    assert body["connection"]["status"] == "failed"
    assert body["connection"]["live_usable"] is False
    assert "test-placeholder" not in res.text
    assert "test-placeholder" not in body["message"]


def test_live_in_app_connect_test_disconnect_roundtrip(client, auth, db_session):
    res = _connect(client, auth, provider="in_app", mode="live")
    assert res.status_code == 200
    body = res.json()
    conn = body["connection"]
    assert body["ok"] is True and body["mode"] == "LIVE"
    assert conn["status"] == "verified_write"
    assert conn["is_mock"] is False and conn["live_usable"] is True
    assert "message_send" in conn["capabilities"]
    assert db_session.query(ConnectionAccount).filter_by(is_mock=False).count() == 1

    tested = client.post(f"/connections/{conn['id']}/test", headers=auth).json()
    assert tested["ok"] is True and tested["category"] == "ok"
    assert tested["connection"]["live_usable"] is True

    gone = client.post(f"/connections/{conn['id']}/disconnect", headers=auth).json()["connection"]
    assert gone["status"] == "disconnected"
    assert gone["live_usable"] is False


def test_overview_summary_reflects_honest_statuses(client, auth):
    base = client.get("/overview", headers=auth).json()["connection_summary"]
    assert set(base) == {p.key for p in PROVIDERS}
    assert set(base.values()) == {"disconnected"}
    _connect(client, auth, provider="openai")
    _connect(client, auth, provider="tiktok", simulate="failed")
    summary = client.get("/overview", headers=auth).json()["connection_summary"]
    assert summary["openai"] == "mock_authorized"
    assert summary["tiktok"] == "failed"
    assert summary["youtube"] == "disconnected"
    assert not (set(summary.values()) & LIVE_USABLE)


def test_analyst_cannot_mutate(client, auth, demo_user, db_session):
    m = db_session.query(Membership).filter(Membership.workspace_id == demo_user["workspace"].id).one()
    m.role = Role.analyst
    db_session.commit()
    assert _connect(client, auth).status_code == 403
    assert client.get("/connections", headers=auth).status_code == 200
