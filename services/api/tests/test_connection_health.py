from datetime import datetime

import pytest

from app.models.connection import ConnectionAccount
from app.providers import PROVIDERS

CATEGORIES = {"ok", "auth_failure", "timeout", "rate_limit", "network", "stale"}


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


def _connect(client, auth, provider="tiktok"):
    return client.post(f"/connections/{provider}/connect", json={"mode": "mock"}, headers=auth).json()["connection"]["id"]


def test_test_endpoint_returns_ping(client, auth, db_session):
    conn = _connect(client, auth)
    res = client.post(f"/connections/{conn}/test", headers=auth)
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data["ping_ms"], int) and data["ping_ms"] >= 0
    assert data["category"] == "ok" and data["category"] in CATEGORIES
    assert datetime.fromisoformat(data["checked_at"])
    assert data["connection"]["last_health_ping_ms"] == data["ping_ms"]
    assert data["connection"]["last_health_category"] == "ok"
    assert data["mode"] == "TESTED_MOCK" and data["connection"]["live_usable"] is False

    row = db_session.query(ConnectionAccount).one()
    assert row.last_health_ping_ms == data["ping_ms"]
    assert row.last_health_checked_at is not None and row.last_health_category == "ok"

    listed = [c for c in client.get("/connections", headers=auth).json() if c["id"] == conn][0]
    assert listed["last_health_category"] == "ok"
    assert "encrypted_token_ref" not in listed


@pytest.mark.parametrize(
    "simulate,expected",
    [("failed", "network"), ("needs_permission", "auth_failure"), ("revoked", "auth_failure"), ("expired", "stale")],
)
def test_ping_categories(client, auth, simulate, expected):
    conn = _connect(client, auth)
    data = client.post(f"/connections/{conn}/test", json={"simulate": simulate}, headers=auth).json()
    assert data["ok"] is False
    assert data["category"] == expected
    assert data["ping_ms"] >= 0 and data["checked_at"]


def test_non_test_actions_have_no_ping(client, auth):
    conn = _connect(client, auth)
    data = client.post(f"/connections/{conn}/refresh", headers=auth).json()
    assert data["ping_ms"] is None and data["category"] is None
