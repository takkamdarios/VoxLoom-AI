import uuid
from datetime import UTC, datetime

import pytest

from app.models.alert import Alert
from app.models.user import Membership, Role, User
from app.providers import PROVIDERS
from app.security import hash_password
from app.services.alerts import emit_alert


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


def test_unread_count_and_filters(client, auth, db_session, demo_user):
    ws = demo_user["workspace"].id
    assert client.get("/alerts/unread-count", headers=auth).json() == {"unread": 0, "by_category": {}}

    emit_alert(db_session, workspace_id=ws, category="system", severity="info", title="A", commit=True)
    emit_alert(db_session, workspace_id=ws, category="connection", severity="error", title="B", commit=True)

    count = client.get("/alerts/unread-count", headers=auth).json()
    assert count == {"unread": 2, "by_category": {"system": 1, "connection": 1}}

    items = client.get("/alerts", headers=auth).json()
    assert {i["title"] for i in items} == {"A", "B"}
    assert all(i["read_at"] is None and i["acknowledged_at"] is None for i in items)
    assert [i["title"] for i in client.get("/alerts", params={"category": "connection"}, headers=auth).json()] == ["B"]

    target = next(i for i in items if i["title"] == "A")["id"]
    res = client.post("/alerts/mark-read", json={"ids": [target]}, headers=auth)
    assert res.json() == {"updated": 1, "unread": 1}
    assert [i["title"] for i in client.get("/alerts", params={"unread": True}, headers=auth).json()] == ["B"]
    assert len(client.get("/alerts", headers=auth).json()) == 2

    ack = client.post("/alerts/acknowledge", json={"ids": [items[0]["id"], items[1]["id"]]}, headers=auth)
    assert ack.json()["unread"] == 0
    assert all(i["acknowledged_at"] and i["read_at"] for i in client.get("/alerts", headers=auth).json())


def test_mark_all_read(client, auth, db_session, demo_user):
    ws = demo_user["workspace"].id
    for t in ("x", "y", "z"):
        emit_alert(db_session, workspace_id=ws, category="system", title=t, commit=True)
    assert client.post("/alerts/mark-read", json={"all": True}, headers=auth).json() == {"updated": 3, "unread": 0}


def test_fingerprint_dedup(db_session, demo_user):
    ws = demo_user["workspace"].id
    first = emit_alert(db_session, workspace_id=ws, category="connection", title="T", fingerprint="fp-1", commit=True)
    again = emit_alert(db_session, workspace_id=ws, category="connection", title="T", fingerprint="fp-1", commit=True)
    assert first[0].id == again[0].id
    assert db_session.query(Alert).count() == 1

    # once read, the same fingerprint may alert again
    first[0].read_at = datetime.now(UTC)
    db_session.commit()
    emit_alert(db_session, workspace_id=ws, category="connection", title="T", fingerprint="fp-1", commit=True)
    assert db_session.query(Alert).count() == 2

    with pytest.raises(ValueError):
        emit_alert(db_session, workspace_id=ws, category="x", severity="bogus", title="T")


def test_fanout_and_shared_rows(client, auth, db_session, demo_user):
    ws = demo_user["workspace"].id
    second = User(id=uuid.uuid4(), email="b@example.com", password_hash=hash_password("x" * 10), display_name="B")
    db_session.add(second)
    db_session.flush()
    db_session.add(Membership(id=uuid.uuid4(), workspace_id=ws, user_id=second.id, role=Role.editor))
    db_session.commit()

    emit_alert(db_session, workspace_id=ws, category="system", title="fan", commit=True)  # per-member copies
    emit_alert(db_session, workspace_id=ws, category="system", title="shared", fanout=False, commit=True)
    emit_alert(db_session, workspace_id=ws, category="system", title="private", user_id=second.id, commit=True)

    assert db_session.query(Alert).filter(Alert.title == "fan").count() == 2
    mine = {i["title"] for i in client.get("/alerts", headers=auth).json()}
    assert mine == {"fan", "shared"}  # not the other member's private alert


def test_alerts_are_workspace_scoped(client, auth, db_session, demo_user):
    emit_alert(db_session, workspace_id=demo_user["other"].id, category="system", title="elsewhere", fanout=False, commit=True)
    assert client.get("/alerts", headers=auth).json() == []
    assert client.get("/alerts/unread-count", headers=auth).json()["unread"] == 0


def test_connection_events_emit_alerts(client, auth):
    conn = client.post("/connections/youtube/connect", json={"mode": "mock"}, headers=auth).json()["connection"]["id"]
    items = client.get("/alerts", params={"category": "connection"}, headers=auth).json()
    assert [i["title"] for i in items] == ["YouTube connected (mock)"]
    assert items[0]["severity"] == "success" and items[0]["href"] == "/connections"
    assert items[0]["metadata"]["connection_id"] == conn

    client.post(f"/connections/{conn}/test", json={"simulate": "failed"}, headers=auth)
    client.post(f"/connections/{conn}/test", json={"simulate": "failed"}, headers=auth)  # deduped
    client.post(f"/connections/{conn}/disconnect", headers=auth)

    titles = sorted(i["title"] for i in client.get("/alerts", headers=auth).json())
    assert titles == [
        "YouTube connected (mock)", "YouTube disconnected (mock)", "YouTube health check failed (mock)",
    ]
    assert client.get("/alerts/unread-count", headers=auth).json()["unread"] == 3

    failed = client.post("/connections/tiktok/connect", json={"mode": "mock", "simulate": "failed"}, headers=auth)
    assert failed.status_code == 200
    assert any(i["title"] == "TikTok connection failed (mock)" for i in client.get("/alerts", headers=auth).json())
