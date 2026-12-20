"""Ayrshare Link Session connect flow (mocked provider — no live network)."""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from app.models.ayrshare import LinkSessionStatus, ProfileProvisioningStatus, SocialProviderProfile
from app.models.connection import ConnectionAccount, ConnectionStatus, ProviderKey
from app.services import token_vault
from app.services.ayrshare.client import AyrshareAPIError
from app.services.ayrshare.profiles import seal_profile_key


@pytest.fixture
def ayrshare_env(monkeypatch):
    monkeypatch.setenv("AYRSHARE_API_KEY", "test-ayrshare-key")
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _seed_profile(db, workspace_id: uuid.UUID) -> SocialProviderProfile:
    row = SocialProviderProfile(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        title=f"voxloom-{workspace_id.hex[:16]}",
        external_ref_id="ref-test",
        encrypted_profile_key=seal_profile_key("PK-TEST"),
        provisioning_status=ProfileProvisioningStatus.active,
        metadata_json={},
    )
    db.add(row)
    db.commit()
    return row


def test_connect_blocked_without_api_key(client, auth, monkeypatch):
    monkeypatch.setenv("AYRSHARE_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    res = client.post(
        "/connections/tiktok/connect",
        headers=auth,
        json={"mode": "live"},
    )
    assert res.status_code == 503
    assert res.json()["detail"]["reason_code"] == "operator_config_required"
    get_settings.cache_clear()


def test_connect_starts_link_session(client, auth, demo_user, db_session, ayrshare_env):
    _seed_profile(db_session, demo_user["workspace"].id)

    fake_session = MagicMock()
    fake_session.id = uuid.uuid4()
    fake_session.session_url = "https://profile.ayrshare.com/?session=ayr_ls_test"
    fake_session.status = LinkSessionStatus.pending

    with patch("app.routers.connections.start_link_session", return_value=fake_session):
        res = client.post(
            "/connections/tiktok/connect",
            headers=auth,
            json={"mode": "live"},
        )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ok"] is True
    assert body["authorization_url"].startswith("https://profile.ayrshare.com/")
    assert body["link_session_id"] == str(fake_session.id)
    assert body["connection"]["status"] == "connecting"
    assert body["connection"]["is_mock"] is False


def test_connect_mode_falls_back_to_grid(ayrshare_env, db_session, demo_user):
    from app.services.ayrshare import linking

    workspace_id = demo_user["workspace"].id
    _seed_profile(db_session, workspace_id)
    calls: list[dict] = []

    class FakeClient:
        def create_link_session(self, profile_key, payload):
            calls.append(payload)
            if payload.get("mode") == "connect":
                raise AyrshareAPIError("Max Pack", code=504)
            return {
                "status": "success",
                "sessionId": "sess-grid",
                "url": "https://profile.ayrshare.com/?session=tok",
                "expiresAt": (datetime.now(UTC) + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
            }

    with patch("app.services.ayrshare.linking.get_settings") as gs:
        settings = MagicMock()
        settings.ayrshare_link_mode = "connect"
        settings.voxloom_public_origin = "https://app.example.com"
        settings.public_web_url = "https://app.example.com"
        gs.return_value = settings
        with patch.object(linking, "get_ayrshare_client", return_value=FakeClient()):
            session = linking.start_link_session(
                db_session,
                workspace_id=workspace_id,
                user_id=demo_user["user"].id,
                platform="instagram",
            )
    assert session.link_mode == "grid"
    assert calls[0]["mode"] == "connect"
    assert calls[1]["mode"] == "grid"
    assert "instagram" in calls[1]["allowedSocial"]


def test_verify_syncs_account(client, auth, demo_user, db_session, ayrshare_env):
    profile = _seed_profile(db_session, demo_user["workspace"].id)
    account = ConnectionAccount(
        id=uuid.uuid4(),
        workspace_id=demo_user["workspace"].id,
        provider_key=ProviderKey.tiktok,
        display_name="TikTok",
        account_ref="ayrshare:tiktok:pending",
        status=ConnectionStatus.connecting,
        is_mock=False,
        capabilities=[],
        metadata_json={"aggregator": "ayrshare"},
    )
    db_session.add(account)
    db_session.commit()

    def _sync(*_a, **_k):
        account.status = ConnectionStatus.verified_write
        account.capabilities = ["publish", "analytics_read"]
        account.display_name = "@creator"
        db_session.flush()
        return account

    with patch("app.routers.connections.require_profile_key", return_value=(profile, "PK-TEST")):
        with patch("app.routers.connections.sync_platform_account", side_effect=_sync):
            res = client.post(f"/connections/{account.id}/verify", headers=auth)
    assert res.status_code == 200, res.text
    assert res.json()["connection"]["live_usable"] is True


def test_webhook_duplicate_hook_id(db_session, demo_user, ayrshare_env):
    from app.services.ayrshare import webhooks

    profile = _seed_profile(db_session, demo_user["workspace"].id)
    profile.webhook_secret_ciphertext = token_vault.seal({"webhookSecret": "whsec"})
    db_session.commit()

    body = {"timeStamp": 1_700_000_000, "hookId": "dup-1", "action": "social", "platform": "tiktok"}
    raw = json.dumps(body, separators=(",", ":")).encode()
    sig = hmac.new(b"whsec", raw, hashlib.sha256).hexdigest()
    headers = {
        "X-Authorization-Timestamp": "1700000000",
        "X-Authorization-Content-SHA256-V2": f"v1={sig}",
    }
    with patch("app.services.ayrshare.webhooks.time.time", return_value=1_700_000_010):
        with patch("app.services.ayrshare.webhooks.sync_platform_account"):
            ok1, r1 = webhooks.ingest_webhook(
                db_session, profile_reference=profile.external_ref_id, raw_body=raw, headers=headers
            )
            db_session.commit()
            ok2, r2 = webhooks.ingest_webhook(
                db_session, profile_reference=profile.external_ref_id, raw_body=raw, headers=headers
            )
    assert ok1 and r1 == "accepted"
    assert ok2 and r2 == "duplicate"
