"""AUD-01..AUD-09 regression suite from the Complete Remediation prompt."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.services.qa_guards import assert_connection_mocks_allowed, connection_mocks_allowed
from app.services.vocab import find_forbidden


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_aud01_mock_hooks_blocked_when_guard_false(client, auth, monkeypatch):
    monkeypatch.setattr("app.services.qa_guards.connection_mocks_allowed", lambda: False)
    res = client.post("/connections/tiktok/connect", json={"mode": "mock"}, headers=auth)
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "QA_HOOKS_FORBIDDEN"


def test_aud01_guard_rejects_production_env(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("VOXLOOM_QA_ALLOW", raising=False)
    get_settings.cache_clear()
    try:
        assert connection_mocks_allowed() is False
        with pytest.raises(HTTPException) as ei:
            assert_connection_mocks_allowed(mode="mock", simulate=None, qa_run_id=None)
        assert ei.value.status_code == 403
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        get_settings.cache_clear()


def test_aud01_mock_connect_allowed_in_test_env(client, auth):
    res = client.post("/connections/tiktok/connect", json={"mode": "mock"}, headers=auth)
    assert res.status_code == 200
    assert res.json()["connection"]["is_mock"] is True


def test_aud02_guardian_cannot_publish(client, auth):
    res = client.post(
        "/permissions/check",
        json={"action_key": "publish_approved_posts", "agent_key": "guardian"},
        headers=auth,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["allowed"] is False
    assert any("guardian" in r for r in body["reasons"])


def test_aud08_publish_requires_live_account(client, auth):
    res = client.post("/permissions/check", json={"action_key": "publish_approved_posts"}, headers=auth)
    assert res.status_code == 200
    body = res.json()
    assert body["allowed"] is False
    assert any("connection_required" in r or "external_writes" in r for r in body["reasons"])


def test_aud08_mock_account_denied_for_publish(client, auth):
    conn = client.post("/connections/tiktok/connect", json={"mode": "mock"}, headers=auth).json()["connection"]
    res = client.post(
        "/permissions/check",
        json={"action_key": "publish_approved_posts", "connection_id": conn["id"], "agent_key": "publisher"},
        headers=auth,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["allowed"] is False
    assert any("mock_account" in r for r in body["reasons"])


def test_aud04_dm_requires_exactly_one_agent(client, auth):
    res = client.post(
        "/war-room/conversations",
        json={"title": "Empty DM", "kind": "agent_dm", "participant_agent_keys": []},
        headers=auth,
    )
    assert res.status_code == 400
    assert res.json()["detail"]["code"] == "DM_REQUIRES_ONE_AGENT"

    res2 = client.post(
        "/war-room/conversations",
        json={"title": "Two DM", "kind": "agent_dm", "participant_agent_keys": ["radar", "echo"]},
        headers=auth,
    )
    assert res2.status_code == 400


def test_aud05_archived_room_rejects_messages(client, auth):
    conv = client.post(
        "/war-room/conversations",
        json={"title": "Archive me", "kind": "war_room"},
        headers=auth,
    ).json()
    client.patch(f"/war-room/conversations/{conv['id']}", json={"archived": True}, headers=auth)
    res = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "should fail"},
        headers=auth,
    )
    assert res.status_code == 409
    assert res.json()["detail"]["code"] == "ROOM_ARCHIVED"


def test_aud07_analyst_cannot_create_room(client, auth, demo_user, db_session):
    from app.models.user import Membership, Role

    m = db_session.query(Membership).filter(Membership.workspace_id == demo_user["workspace"].id).one()
    m.role = Role.analyst
    db_session.commit()
    res = client.post(
        "/war-room/conversations",
        json={"title": "Analyst room", "kind": "war_room"},
        headers=auth,
    )
    assert res.status_code == 403


def test_aud09_unicode_offsets_for_eszett(client, auth):
    hits = find_forbidden("ß test", ["test"])
    assert len(hits) == 1
    assert hits[0]["term"] == "test"
    assert hits[0]["start"] == 2
    assert hits[0]["end"] == 6
    # Must not highlight the trailing half of the ß expansion ("est")
    assert "est" != hits[0]["term"] or hits[0]["start"] != 3


def test_aud14_whitespace_message_rejected(client, auth):
    conv = client.post(
        "/war-room/conversations",
        json={"title": "Whitespace", "kind": "war_room"},
        headers=auth,
    ).json()
    res = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "   \n\t  "},
        headers=auth,
    )
    assert res.status_code == 422


def test_aud06_overview_accepts_filter_query(client, auth):
    res = client.get("/overview?range=7d&platform=tiktok&compare=true", headers=auth)
    assert res.status_code == 200
    body = res.json()
    assert "connection_summary" in body
    assert set(body["connection_summary"].keys()) <= {"tiktok"} or body["connection_summary"] == {}
