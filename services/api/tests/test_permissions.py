import uuid

import pytest

from app.models.connection import ConnectionAccount
from app.models.permission import ACTION_KEYS, AgentActionPermission, PermissionAudit
from app.models.user import Membership, Role, User
from app.security import hash_password


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _member_headers(client, db_session, demo_user, role: Role, email: str):
    user = User(id=uuid.uuid4(), email=email, password_hash=hash_password("member-password-1"), display_name=email)
    db_session.add(user)
    db_session.flush()
    db_session.add(Membership(id=uuid.uuid4(), workspace_id=demo_user["workspace"].id, user_id=user.id, role=role))
    db_session.commit()
    client.post("/auth/login", json={"email": email, "password": "member-password-1"})
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _connection(client, auth) -> str:
    res = client.post("/connections/tiktok/connect", json={"mode": "mock"}, headers=auth)
    assert res.status_code == 200
    return res.json()["connection"]["id"]


def test_defaults_all_enabled_and_no_delete_actions(client, auth):
    res = client.get("/permissions", headers=auth)
    assert res.status_code == 200
    data = res.json()
    assert set(data["permissions"]) == set(ACTION_KEYS) and len(ACTION_KEYS) == 19
    assert all(data["permissions"].values())
    assert set(data["sources"].values()) == {"system_default"}
    assert data["version"] == 0 and data["connection_id"] is None
    assert not any("delete" in k for k in data["permissions"])
    assert set(data["forbidden_actions"]) == {"delete_post", "delete_comment", "delete_message"}


def test_put_updates_and_audits(client, auth, db_session):
    res = client.put("/permissions", json={"permissions": {"publish_approved_posts": False}}, headers=auth)
    assert res.status_code == 200
    data = res.json()
    assert data["permissions"]["publish_approved_posts"] is False
    assert data["permissions"]["read_posts"] is True
    assert data["sources"]["publish_approved_posts"] == "workspace_default"
    assert data["version"] == 1

    audit = db_session.query(PermissionAudit).all()
    assert len(audit) == 1
    assert (audit[0].action_key, audit[0].old_value, audit[0].new_value) == ("publish_approved_posts", True, False)
    assert audit[0].actor_user_id is not None

    # no-op write does not bump the version or add audit rows
    res = client.put("/permissions", json={"permissions": {"publish_approved_posts": False}}, headers=auth)
    assert res.json()["version"] == 1
    assert db_session.query(PermissionAudit).count() == 1

    log = client.get("/permissions/audit", headers=auth).json()
    assert [a["action_key"] for a in log] == ["publish_approved_posts"]


def test_connection_override_inherits_workspace_default(client, auth):
    conn = _connection(client, auth)
    client.put("/permissions", json={"permissions": {"create_posts": False}}, headers=auth)

    inherited = client.get("/permissions", params={"connection_id": conn}, headers=auth).json()
    assert inherited["permissions"]["create_posts"] is False
    assert inherited["sources"]["create_posts"] == "workspace_default"
    assert inherited["version"] == 0

    res = client.put(
        "/permissions", json={"connection_id": conn, "permissions": {"create_posts": True}}, headers=auth
    )
    assert res.status_code == 200
    assert res.json()["permissions"]["create_posts"] is True
    assert res.json()["sources"]["create_posts"] == "connection"
    # workspace default untouched
    assert client.get("/permissions", headers=auth).json()["permissions"]["create_posts"] is False


def test_delete_actions_rejected(client, auth, db_session):
    for key in ("delete_post", "delete_comment", "delete_message", "DELETE_post", "purge_delete_all"):
        res = client.put("/permissions", json={"permissions": {key: True}}, headers=auth)
        assert res.status_code == 400, key
        assert res.json()["detail"]["code"] == "DELETE_ACTIONS_FORBIDDEN"
        res = client.put("/permissions", json={"permissions": {key: False}}, headers=auth)
        assert res.status_code == 400
    # mixed with valid keys: nothing is written
    res = client.put("/permissions", json={"permissions": {"read_posts": False, "delete_post": True}}, headers=auth)
    assert res.status_code == 400
    assert db_session.query(AgentActionPermission).count() == 0
    assert db_session.query(PermissionAudit).count() == 0

    for key in ("delete_post", "delete_comment", "delete_message"):
        chk = client.post("/permissions/check", json={"action_key": key}, headers=auth)
        assert chk.status_code == 200
        assert chk.json()["allowed"] is False
        assert chk.json()["reasons"]


def test_unknown_action_key_rejected(client, auth):
    res = client.put("/permissions", json={"permissions": {"launch_rockets": True}}, headers=auth)
    assert res.status_code == 400
    assert res.json()["detail"]["code"] == "UNKNOWN_ACTION_KEY"


def test_version_conflict(client, auth):
    first = client.put(
        "/permissions", json={"permissions": {"read_posts": False}, "expected_version": 0}, headers=auth
    )
    assert first.status_code == 200 and first.json()["version"] == 1

    stale = client.put(
        "/permissions", json={"permissions": {"read_posts": True}, "expected_version": 0}, headers=auth
    )
    assert stale.status_code == 409
    detail = stale.json()["detail"]
    assert detail["code"] == "VERSION_CONFLICT" and detail["current_version"] == 1
    assert client.get("/permissions", headers=auth).json()["permissions"]["read_posts"] is False

    fresh = client.put(
        "/permissions", json={"permissions": {"read_posts": True}, "expected_version": 1}, headers=auth
    )
    assert fresh.status_code == 200 and fresh.json()["version"] == 2


def test_check_reasons_and_scoping(client, auth, db_session, demo_user):
    conn = _connection(client, auth)
    ok = client.post("/permissions/check", json={"action_key": "read_posts", "connection_id": conn}, headers=auth)
    assert ok.json() == {
        "allowed": True, "action_key": "read_posts", "connection_id": conn, "agent_key": None, "reasons": [],
    }

    client.put("/permissions", json={"connection_id": conn, "permissions": {"read_posts": False}}, headers=auth)
    denied = client.post(
        "/permissions/check", json={"action_key": "read_posts", "connection_id": conn, "agent_key": "atlas"},
        headers=auth,
    ).json()
    assert denied["allowed"] is False and denied["reasons"] == ["disabled_by_connection"]

    unknown_agent = client.post(
        "/permissions/check", json={"action_key": "create_reports", "agent_key": "nobody"}, headers=auth
    ).json()
    assert unknown_agent["allowed"] is False

    assert client.post("/permissions/check", json={"action_key": "nope"}, headers=auth).status_code == 400

    # a connection id from another workspace is indistinguishable from a missing one
    other_conn = ConnectionAccount(
        id=uuid.uuid4(), workspace_id=demo_user["other"].id, provider_key="tiktok", display_name="x",
        account_ref="mock:default", is_mock=True,
    )
    db_session.add(other_conn)
    db_session.commit()
    assert client.get("/permissions", params={"connection_id": str(other_conn.id)}, headers=auth).status_code == 404


def test_put_rbac(client, db_session, demo_user):
    ws = {"X-Workspace-Id": str(demo_user["workspace"].id)}
    editor = _member_headers(client, db_session, demo_user, Role.editor, "editor@example.com")
    body = {"permissions": {"read_posts": False}}
    assert client.put("/permissions", json=body, headers=editor).status_code == 403
    assert client.get("/permissions/audit", headers=editor).status_code == 403
    # members may still read and check
    assert client.get("/permissions", headers=editor).status_code == 200
    assert client.post("/permissions/check", json={"action_key": "read_posts"}, headers=editor).status_code == 200

    analyst = _member_headers(client, db_session, demo_user, Role.analyst, "analyst@example.com")
    assert client.put("/permissions", json=body, headers=analyst).status_code == 403

    admin = _member_headers(client, db_session, demo_user, Role.admin, "admin@example.com")
    assert client.put("/permissions", json=body, headers=admin).status_code == 200
    assert ws  # workspace header shared by all members


def test_permissions_require_auth(client, demo_user):
    headers = {"X-Workspace-Id": str(demo_user["workspace"].id)}
    assert client.get("/permissions", headers=headers).status_code == 401
    assert client.put("/permissions", json={"permissions": {"read_posts": False}}, headers=headers).status_code == 401
