import pytest

from app.models.user import SessionToken

PASSWORD = "demo-password-change-me"


@pytest.fixture()
def logged_in(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": PASSWORD})
    assert res.status_code == 200
    return demo_user


def test_profile_patch_updates_fields(client, logged_in):
    res = client.patch(
        "/auth/me/profile",
        json={"display_name": "  New Name ", "locale": "fr", "timezone": "Europe/Paris"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["display_name"] == "New Name"
    assert data["locale"] == "fr"
    assert data["timezone"] == "Europe/Paris"
    assert "password_hash" not in data

    me = client.get("/auth/me").json()["user"]
    assert me["timezone"] == "Europe/Paris" and me["display_name"] == "New Name"

    # partial update keeps the rest; explicit null clears the personal timezone
    res = client.patch("/auth/me/profile", json={"timezone": None})
    assert res.status_code == 200
    assert res.json()["timezone"] is None
    assert res.json()["display_name"] == "New Name"


def test_profile_patch_validation(client, logged_in):
    assert client.patch("/auth/me/profile", json={"timezone": "Mars/Olympus"}).status_code == 422
    assert client.patch("/auth/me/profile", json={"locale": "xx"}).status_code == 422
    assert client.patch("/auth/me/profile", json={"display_name": "   "}).status_code == 422


def test_profile_requires_auth(client):
    assert client.patch("/auth/me/profile", json={"locale": "en"}).status_code == 401


def test_password_change(client, logged_in):
    bad = client.post("/auth/me/password", json={"current_password": "wrong-password", "new_password": "brand-new-pass-1"})
    assert bad.status_code == 400
    same = client.post("/auth/me/password", json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert same.status_code == 400
    short = client.post("/auth/me/password", json={"current_password": PASSWORD, "new_password": "short"})
    assert short.status_code == 422

    ok = client.post("/auth/me/password", json={"current_password": PASSWORD, "new_password": "brand-new-pass-1"})
    assert ok.status_code == 200
    assert ok.json() == {"ok": True, "revoked_other_sessions": 0}

    client.post("/auth/logout")
    assert client.post("/auth/login", json={"email": "demo@example.com", "password": PASSWORD}).status_code == 401
    assert (
        client.post("/auth/login", json={"email": "demo@example.com", "password": "brand-new-pass-1"}).status_code
        == 200
    )


def test_password_change_revokes_other_sessions(client, logged_in, db_session):
    # A second login creates another session for the same user; the client cookie is now the newer one.
    other = client.post("/auth/login", json={"email": "demo@example.com", "password": PASSWORD})
    assert other.status_code == 200
    assert db_session.query(SessionToken).filter(SessionToken.revoked_at.is_(None)).count() == 2

    res = client.post(
        "/auth/me/password",
        json={"current_password": PASSWORD, "new_password": "brand-new-pass-1", "revoke_other_sessions": True},
    )
    assert res.status_code == 200
    assert res.json()["revoked_other_sessions"] == 1
    assert db_session.query(SessionToken).filter(SessionToken.revoked_at.is_(None)).count() == 1
    assert client.get("/auth/me").status_code == 200  # current session survives


def test_email_change_is_blocked_external(client, logged_in):
    res = client.post("/auth/me/email", json={"new_email": "new@example.com", "current_password": PASSWORD})
    assert res.status_code == 501
    detail = res.json()["detail"]
    assert detail["code"] == "BLOCKED_EXTERNAL"
    assert "SMTP" in detail["message"]
    assert client.get("/auth/me").json()["user"]["email"] == "demo@example.com"
