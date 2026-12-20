"""Live Meta adapters for Facebook Pages + Instagram (Facebook Login / Graph API)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec

GRAPH_VERSION = "v21.0"
AUTHORIZE_URL = f"https://www.facebook.com/{GRAPH_VERSION}/dialog/oauth"
TOKEN_URL = f"https://graph.facebook.com/{GRAPH_VERSION}/oauth/access_token"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

FACEBOOK_SCOPES = "public_profile,pages_show_list,pages_read_engagement,pages_read_user_content"
INSTAGRAM_SCOPES = (
    "public_profile,pages_show_list,pages_read_engagement,"
    "instagram_basic,instagram_manage_insights,business_management"
)


def _app_id() -> str:
    return (os.environ.get("META_APP_ID") or "").strip()


def _app_secret() -> str:
    return (os.environ.get("META_APP_SECRET") or "").strip()


def build_authorize_url(*, redirect_uri: str, state: str, scopes: str, code_challenge: str = "") -> str:
    params = {
        "client_id": _app_id(),
        "redirect_uri": redirect_uri,
        "state": state,
        "response_type": "code",
        "scope": scopes,
    }
    if code_challenge:
        params["code_challenge"] = code_challenge
        params["code_challenge_method"] = "S256"
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(*, code: str, redirect_uri: str, code_verifier: str = "") -> dict[str, Any]:
    params = {
        "client_id": _app_id(),
        "client_secret": _app_secret(),
        "redirect_uri": redirect_uri,
        "code": code,
    }
    if code_verifier and code_verifier != "none":
        params["code_verifier"] = code_verifier
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(TOKEN_URL, params=params)
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error") or {}
        msg = err.get("message") if isinstance(err, dict) else payload.get("error_description")
        raise RuntimeError(str(msg or res.text or "meta_token_exchange_failed"))
    return payload


def fetch_facebook_identity(access_token: str) -> dict[str, Any]:
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        me = client.get(f"{GRAPH_BASE}/me", params={"fields": "id,name,link", "access_token": access_token})
        pages = client.get(
            f"{GRAPH_BASE}/me/accounts",
            params={"fields": "id,name,link,access_token", "access_token": access_token},
        )
    me_payload = me.json() if me.content else {}
    if me.status_code >= 400:
        raise RuntimeError(str((me_payload.get("error") or {}).get("message") or me.text or "me_failed"))
    pages_payload = pages.json() if pages.content else {}
    page_list = pages_payload.get("data") if isinstance(pages_payload, dict) else []
    first = page_list[0] if isinstance(page_list, list) and page_list else None
    return {
        "user_id": me_payload.get("id"),
        "display_name": (first or {}).get("name") or me_payload.get("name") or "Facebook",
        "profile_url": (first or {}).get("link") or me_payload.get("link"),
        "page_id": (first or {}).get("id"),
        "page_access_token": (first or {}).get("access_token"),
        "pages": page_list or [],
        "needs_page": first is None,
    }


def fetch_instagram_identity(access_token: str) -> dict[str, Any]:
    fb = fetch_facebook_identity(access_token)
    page_id = fb.get("page_id")
    page_token = fb.get("page_access_token") or access_token
    if not page_id:
        return {
            "user_id": fb.get("user_id"),
            "display_name": fb.get("display_name") or "Instagram",
            "profile_url": None,
            "instagram_business_account_id": None,
            "pages": fb.get("pages") or [],
            "needs_page": True,
        }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(
            f"{GRAPH_BASE}/{page_id}",
            params={
                "fields": "instagram_business_account{id,username,name,profile_picture_url}",
                "access_token": page_token,
            },
        )
    payload = res.json() if res.content else {}
    if res.status_code >= 400:
        raise RuntimeError(str((payload.get("error") or {}).get("message") or res.text or "ig_lookup_failed"))
    ig = (payload.get("instagram_business_account") or {}) if isinstance(payload, dict) else {}
    username = (ig.get("username") or "").lstrip("@")
    return {
        "user_id": ig.get("id") or fb.get("user_id"),
        "display_name": ig.get("name") or username or fb.get("display_name") or "Instagram",
        "profile_url": f"https://www.instagram.com/{username}" if username else None,
        "instagram_business_account_id": ig.get("id"),
        "page_id": page_id,
        "page_access_token": page_token,
        "needs_page": not bool(ig.get("id")),
    }


def refresh_access_token(token: str) -> dict[str, Any]:
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": _app_id(),
        "client_secret": _app_secret(),
        "fb_exchange_token": token,
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(TOKEN_URL, params=params)
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error") or {}
        msg = err.get("message") if isinstance(err, dict) else None
        raise RuntimeError(str(msg or res.text or "meta_refresh_failed"))
    return payload


def revoke_token(token: str) -> None:
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        client.delete(f"{GRAPH_BASE}/me/permissions", params={"access_token": token})


def token_expiry(payload: dict[str, Any]) -> datetime | None:
    seconds = payload.get("expires_in")
    if not isinstance(seconds, (int, float)) or seconds <= 0:
        return None
    return datetime.now(UTC) + timedelta(seconds=int(seconds))


def _pending(message: str, scopes: str) -> AdapterResult:
    return AdapterResult(
        ok=True,
        status=S.connecting,
        mode=MODE_LIVE,
        message=message,
        transitions=(S.connecting.value,),
        metadata={"oauth": "pending", "scopes": scopes},
    )


def _usable_test(snapshot: AccountSnapshot, label: str) -> AdapterResult:
    if snapshot.status not in (S.authorized_read_only, S.verified_write):
        return AdapterResult(
            ok=False, status=snapshot.status, mode=MODE_LIVE,
            message=f"Account is {snapshot.status.value}; reconnect to retry.",
            last_error=snapshot.last_error, transitions=(snapshot.status.value,),
            metadata={"health_category": "auth_failure", "needs_token_probe": True},
        )
    return AdapterResult(
        ok=True, status=snapshot.status, mode=MODE_LIVE, message=f"{label} session looks valid.",
        capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
        metadata={"health_category": "ok", "needs_token_probe": True},
    )


class FacebookLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = True
    oauth_pkce_mode = "none"
    default_scopes = FACEBOOK_SCOPES

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate, spec
        return _pending("Redirect to Meta to authorize Facebook Page read access.", self.default_scopes)

    def complete_from_tokens(
        self, spec: ProviderSpec, *, token_payload: dict[str, Any], user: dict[str, Any], scopes: str
    ) -> AdapterResult:
        del spec
        granted = [s.strip() for s in scopes.split(",") if s.strip()]
        if user.get("needs_page"):
            return AdapterResult(
                ok=False, status=S.needs_permission, mode=MODE_LIVE,
                message="No Facebook Page was authorized. Reconnect and grant Page access.",
                last_error="no_page",
                transitions=(S.connecting.value, S.needs_permission.value),
                metadata={"granted_scopes": granted, "open_id": str(user.get("user_id") or "")},
            )
        return AdapterResult(
            ok=True, status=S.authorized_read_only, mode=MODE_LIVE,
            message="Facebook connected with Page read scopes.",
            capabilities=("page_insights_read", "profile_read"),
            verified=True, expires_at=token_expiry(token_payload),
            transitions=(S.connecting.value, S.authorized_read_only.value),
            metadata={
                "open_id": str(user.get("page_id") or user.get("user_id") or ""),
                "display_name": user.get("display_name"),
                "profile_url": user.get("profile_url"),
                "granted_scopes": granted,
                "page_id": user.get("page_id"),
            },
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        return _usable_test(snapshot, "Facebook")

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=MODE_LIVE, message="Facebook disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
            metadata={"needs_token_revoke": True},
        )


class InstagramLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = True
    oauth_pkce_mode = "none"
    default_scopes = INSTAGRAM_SCOPES

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate, spec
        return _pending(
            "Redirect to Meta to authorize Instagram Business insights (via Facebook Login).",
            self.default_scopes,
        )

    def complete_from_tokens(
        self, spec: ProviderSpec, *, token_payload: dict[str, Any], user: dict[str, Any], scopes: str
    ) -> AdapterResult:
        del spec
        granted = [s.strip() for s in scopes.split(",") if s.strip()]
        if user.get("needs_page") or not user.get("instagram_business_account_id"):
            return AdapterResult(
                ok=False, status=S.needs_permission, mode=MODE_LIVE,
                message=(
                    "No Instagram Business account linked to an authorized Facebook Page. "
                    "Connect a Professional Instagram account to a Page, then reconnect."
                ),
                last_error="no_instagram_business_account",
                transitions=(S.connecting.value, S.needs_permission.value),
                metadata={"granted_scopes": granted, "open_id": str(user.get("user_id") or "")},
            )
        return AdapterResult(
            ok=True, status=S.authorized_read_only, mode=MODE_LIVE,
            message="Instagram connected with insights read scopes.",
            capabilities=("insights_read", "profile_read"),
            verified=True, expires_at=token_expiry(token_payload),
            transitions=(S.connecting.value, S.authorized_read_only.value),
            metadata={
                "open_id": str(user.get("instagram_business_account_id")),
                "display_name": user.get("display_name"),
                "profile_url": user.get("profile_url"),
                "granted_scopes": granted,
                "page_id": user.get("page_id"),
            },
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        return _usable_test(snapshot, "Instagram")

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=MODE_LIVE, message="Instagram disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
            metadata={"needs_token_revoke": True},
        )
