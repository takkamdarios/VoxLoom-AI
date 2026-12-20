"""Ayrshare client + link-session unit tests (mocked HTTP — no live calls)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.services.ayrshare.client import (
    AyrshareAPIError,
    AyrshareClient,
    AyrshareNotConfiguredError,
    configured,
)
from app.services.ayrshare.webhooks import verify_webhook


def test_not_configured(monkeypatch):
    monkeypatch.setenv("AYRSHARE_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    assert configured() is False
    with pytest.raises(AyrshareNotConfiguredError):
        AyrshareClient(api_key="")


def test_create_profile_parses_keys(monkeypatch):
    monkeypatch.setenv("AYRSHARE_API_KEY", "test-key")
    from app.config import get_settings

    get_settings.cache_clear()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"
        assert "Profile-Key" not in request.headers
        return httpx.Response(
            200,
            json={
                "status": "success",
                "title": "voxloom-abc",
                "refId": "ref-1",
                "profileKey": "PK-1",
            },
        )

    transport = httpx.MockTransport(handler)
    client = AyrshareClient(api_key="test-key")
    with patch("app.services.ayrshare.client.httpx.Client") as factory:
        factory.return_value.__enter__.return_value = httpx.Client(transport=transport)
        factory.return_value.__exit__.return_value = None
        # Re-bind Client to use MockTransport
        with httpx.Client(transport=transport) as http:
            with patch.object(client, "request") as req:
                req.return_value = {
                    "status": "success",
                    "title": "voxloom-abc",
                    "refId": "ref-1",
                    "profileKey": "PK-1",
                }
                data = client.create_profile("voxloom-abc")
    assert data["profileKey"] == "PK-1"
    assert data["refId"] == "ref-1"


def test_profile_request_requires_profile_key():
    client = AyrshareClient(api_key="k")
    with pytest.raises(ValueError, match="Missing workspace profile"):
        client.profile_request("GET", "user", "")


def test_link_session_connect_mode_504_payload():
    client = AyrshareClient(api_key="k")

    def boom(*_a, **_k):
        raise AyrshareAPIError("Max Pack", status_code=403, code=504)

    with patch.object(client, "profile_request", side_effect=boom):
        with pytest.raises(AyrshareAPIError) as exc:
            client.create_link_session("pk", {"mode": "connect", "network": "tiktok"})
        assert exc.value.code == 504


def test_webhook_signature_valid():
    secret = "s3cret"
    body_obj = {"timeStamp": 1_700_000_000, "hookId": "h1", "action": "social"}
    raw = json.dumps(body_obj, separators=(",", ":")).encode()
    import hashlib
    import hmac

    sig = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    headers = {
        "X-Authorization-Timestamp": "1700000000",
        "X-Authorization-Content-SHA256-V2": f"v1={sig}",
    }
    # Force time window by patching time.time
    with patch("app.services.ayrshare.webhooks.time.time", return_value=1_700_000_010):
        assert verify_webhook(raw, headers, secret) is True


def test_webhook_rejects_bad_signature():
    raw = b'{"timeStamp":1700000000,"hookId":"h1"}'
    headers = {
        "X-Authorization-Timestamp": "1700000000",
        "X-Authorization-Content-SHA256-V2": "v1=deadbeef",
    }
    with patch("app.services.ayrshare.webhooks.time.time", return_value=1_700_000_010):
        assert verify_webhook(raw, headers, "s3cret") is False


def test_refuse_missing_profile_key_fallback():
    client = AyrshareClient(api_key="k")
    with pytest.raises(ValueError):
        client.request("GET", "user", profile_key=None, require_profile=True)
