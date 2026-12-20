"""Live YouTube adapter via Google OAuth 2.0 (read-only analytics scopes)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

DEFAULT_SCOPES = " ".join(
    [
        "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly",
        "openid",
        "email",
        "profile",
    ]
)


def _client_id() -> str:
    return (os.environ.get("GOOGLE_CLIENT_ID") or os.environ.get("YOUTUBE_CLIENT_ID") or "").strip()


def _client_secret() -> str:
    return (os.environ.get("GOOGLE_CLIENT_SECRET") or os.environ.get("YOUTUBE_CLIENT_SECRET") or "").strip()


def build_authorize_url(*, redirect_uri: str, state: str, code_challenge: str, scopes: str = DEFAULT_SCOPES) -> str:
    params = {
        "client_id": _client_id(),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scopes,
        "state": state,
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(*, code: str, redirect_uri: str, code_verifier: str) -> dict[str, Any]:
    data = {
        "code": code,
        "client_id": _client_id(),
        "client_secret": _client_secret(),
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.post(TOKEN_URL, data=data)
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        raise RuntimeError(str(payload.get("error_description") or payload.get("error") or res.text or "google_token_failed"))
    return payload


def refresh_access_token(refresh_token: str) -> dict[str, Any]:
    data = {
        "client_id": _client_id(),
        "client_secret": _client_secret(),
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.post(TOKEN_URL, data=data)
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        raise RuntimeError(str(payload.get("error_description") or payload.get("error") or res.text or "google_refresh_failed"))
    return payload


def revoke_token(token: str) -> None:
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        client.post(REVOKE_URL, data={"token": token})


def fetch_channel(access_token: str) -> dict[str, Any]:
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(
            CHANNELS_URL,
            params={"part": "snippet,statistics", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
    payload = res.json() if res.content else {}
    if res.status_code >= 400:
        raise RuntimeError(str((payload.get("error") or {}).get("message") or res.text or "youtube_channel_failed"))
    items = payload.get("items") or []
    if not items:
        return {"channel_id": None, "display_name": "YouTube", "profile_url": None, "needs_channel": True}
    ch = items[0]
    snippet = ch.get("snippet") or {}
    custom = snippet.get("customUrl") or ""
    channel_id = ch.get("id")
    profile = f"https://www.youtube.com/{custom}" if custom.startswith("@") else (
        f"https://www.youtube.com/channel/{channel_id}" if channel_id else None
    )
    return {
        "channel_id": channel_id,
        "display_name": snippet.get("title") or "YouTube",
        "profile_url": profile,
        "needs_channel": False,
    }


def token_expiry(payload: dict[str, Any]) -> datetime | None:
    seconds = payload.get("expires_in")
    if not isinstance(seconds, (int, float)) or seconds <= 0:
        return None
    return datetime.now(UTC) + timedelta(seconds=int(seconds))


class YouTubeLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = True
    oauth_pkce_mode = "b64url_s256"
    default_scopes = DEFAULT_SCOPES

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate, spec
        return AdapterResult(
            ok=True, status=S.connecting, mode=self.mode,
            message="Redirect to Google to authorize YouTube read access.",
            transitions=(S.connecting.value,),
            metadata={"oauth": "pending", "scopes": self.default_scopes},
        )

    def complete_from_tokens(
        self, spec: ProviderSpec, *, token_payload: dict[str, Any], user: dict[str, Any], scopes: str
    ) -> AdapterResult:
        del spec
        granted = [s for s in (token_payload.get("scope") or scopes or "").split() if s]
        if user.get("needs_channel") or not user.get("channel_id"):
            return AdapterResult(
                ok=False, status=S.needs_permission, mode=MODE_LIVE,
                message="No YouTube channel found on this Google account.",
                last_error="no_channel",
                transitions=(S.connecting.value, S.needs_permission.value),
                metadata={"granted_scopes": granted, "open_id": ""},
            )
        return AdapterResult(
            ok=True, status=S.authorized_read_only, mode=MODE_LIVE,
            message="YouTube connected with analytics read scopes.",
            capabilities=("analytics_read", "profile_read"),
            verified=True, expires_at=token_expiry(token_payload),
            transitions=(S.connecting.value, S.authorized_read_only.value),
            metadata={
                "open_id": str(user.get("channel_id")),
                "display_name": user.get("display_name"),
                "profile_url": user.get("profile_url"),
                "granted_scopes": granted,
            },
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status not in (S.authorized_read_only, S.verified_write):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message=f"Account is {snapshot.status.value}; reconnect to retry.",
                last_error=snapshot.last_error, transitions=(snapshot.status.value,),
                metadata={"health_category": "auth_failure", "needs_token_probe": True},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message="YouTube session looks valid.",
            capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
            metadata={"health_category": "ok", "needs_token_probe": True},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="YouTube disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
            metadata={"needs_token_revoke": True},
        )
