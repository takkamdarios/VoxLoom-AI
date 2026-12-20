from __future__ import annotations

import pytest


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_whatsapp_preference_requires_consent_and_e164(client, auth):
    empty = client.get("/notifications/preferences", headers=auth)
    assert empty.status_code == 200
    assert empty.json()["whatsapp"] is None

    bad = client.put(
        "/notifications/preferences/whatsapp",
        json={"phone_e164": "0470123456", "consent": True},
        headers=auth,
    )
    assert bad.status_code == 422

    saved = client.put(
        "/notifications/preferences/whatsapp",
        json={"phone_e164": "+32470123456", "consent": True},
        headers=auth,
    )
    assert saved.status_code == 200
    assert saved.json()["destination"] == "+32470123456"
    assert saved.json()["consent_at"] is not None

    got = client.get("/notifications/preferences", headers=auth).json()
    assert got["whatsapp"]["destination"] == "+32470123456"


def test_whatsapp_sends_blocked_without_flags():
    from app.services.notification_delivery import whatsapp_send_permitted

    assert whatsapp_send_permitted(test_flag=False) is False
    assert whatsapp_send_permitted(test_flag=True) is False