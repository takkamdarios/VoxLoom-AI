"""Live Meta adapters: Facebook Login (Pages) + Instagram Business Login.

Facebook: https://www.facebook.com/{version}/dialog/oauth + Graph API
Instagram: https://www.instagram.com/oauth/authorize + graph.instagram.com
  (Instagram API with Instagram Login — preferred for creators; no Page required)
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec
from app.services.provider_creds import get_cred

GRAPH_VERSION = "v21.0"
FB_AUTHORIZE_URL = f"https://www.facebook.com/{GRAPH_VERSION}/dialog/oauth"
FB_TOKEN_URL = f"https://graph.facebook.com/{GRAPH_VERSION}/oauth/access_token"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

IG_AUTHORIZE_URL = "https://www.instagram.com/oauth/authorize"
IG_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
IG_GRAPH_BASE = f"https://graph.instagram.com/{GRAPH_VERSION}"
IG_EXCHANGE_URL = "https://graph.instagram.com/access_token"
IG_REFRESH_URL = "https://graph.instagram.com/refresh_access_token"

HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)

FACEBOOK_SCOPES = "public_profile,pages_show_list,pages_read_engagement,pages_read_user_content"
# Meta deprecated bare business_* scopes (Jan 2025). Read-only first for influencers.
INSTAGRAM_SCOPES = "instagram_business_basic"


def _meta_app_id() -> str:
    return get_cred("META_APP_ID")


def _meta_app_secret() -> str:
    return get_cred("META_APP_SECRET")


def _ig_app_id() -> str:
    return get_cred("INSTAGRAM_APP_ID") or get_cred("META_APP_ID")


def _ig_app_secret() -> str:
    return get_cred("INSTAGRAM_APP_SECRET") or get_cred("META_APP_SECRET")


def build_authorize_url(*, redirect_uri: str, state: str, scopes: str, code_challenge: str = "") -> str:
    """Facebook Login authorize URL (Pages)."""
    params = {
        "client_id": _meta_app_id(),
        "redirect_uri": redirect_uri,
        "state": state,
        "response_type": "code",
        "scope": scopes,
    }
    if code_challenge:
        params["code_challenge"] = code_challenge
        params["code_challenge_method"] = "S256"
    return f"{FB_AUTHORIZE_URL}?{urlencode(params)}"


def build_instagram_authorize_url(*, redirect_uri: str, state: str, scopes: str = INSTAGRAM_SCOPES) -> str:
    """Instagram Business Login — creators sign in with Instagram (no Facebook Page required)."""
    params = {
        "client_id": _ig_app_id(),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scopes,
        "state": state,
    }
    return f"{IG_AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(*, code: str, redirect_uri: str, code_verifier: str = "") -> dict[str, Any]:
    """Facebook Login code → short-lived user token."""
    params = {
        "client_id": _meta_app_id(),
        "client_secret": _meta_app_secret(),
        "redirect_uri": redirect_uri,
        "code": code,
    }
    if code_verifier and code_verifier != "none":
        params["code_verifier"] = code_verifier
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(FB_TOKEN_URL, params=params)
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error") or {}
        msg = err.get("message") if isinstance(err, dict) else payload.get("error_description")
        raise RuntimeError(str(msg or res.text or "meta_token_exchange_failed"))
    return payload


def _normalize_ig_token_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Instagram token endpoint may return flat JSON or a data[] wrapper."""
    if "access_token" in payload:
        return payload
    data = payload.get("data")
    if isinstance(data, list) and data and isinstance(data[0], dict) and data[0].get("access_token"):
        first = data[0]
        out = dict(first)
        if "permissions" in first and "scope" not in out:
            perms = first["permissions"]
            out["scope"] = ",".join(perms) if isinstance(perms, list) else str(perms)
        return out
    return payload


def exchange_instagram_code(*, code: str, redirect_uri: str) -> dict[str, Any]:
    """Authorization code → short-lived IG token, then long-lived (60d) when possible."""
    # Strip trailing #_ Meta sometimes appends on redirect.
    clean_code = code.split("#")[0].strip()
    data = {
        "client_id": _ig_app_id(),
        "client_secret": _ig_app_secret(),
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
        "code": clean_code,
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.post(IG_TOKEN_URL, data=data)
    payload = _normalize_ig_token_payload(res.json() if res.content else {})
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error_message") or payload.get("error_type") or payload.get("error")
        if isinstance(err, dict):
            err = err.get("message")
        raise RuntimeError(str(err or res.text or "instagram_token_exchange_failed"))

    short = payload["access_token"]
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            long_res = client.get(
                IG_EXCHANGE_URL,
                params={
                    "grant_type": "ig_exchange_token",
                    "client_secret": _ig_app_secret(),
                    "access_token": short,
                },
            )
        long_payload = long_res.json() if long_res.content else {}
        if long_res.status_code < 400 and long_payload.get("access_token"):
            merged = {**payload, **long_payload}
            return merged
    except Exception:
        pass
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
    """Instagram Login /me — professional account without a Facebook Page."""
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(
            f"{IG_GRAPH_BASE}/me",
            params={
                "fields": "user_id,username,name,account_type,profile_picture_url",
                "access_token": access_token,
            },
        )
    payload = res.json() if res.content else {}
    if res.status_code >= 400:
        err = payload.get("error") if isinstance(payload, dict) else None
        msg = err.get("message") if isinstance(err, dict) else None
        raise RuntimeError(str(msg or res.text or "instagram_me_failed"))

    # Some responses wrap in data[]; prefer flat fields.
    row = payload
    if isinstance(payload.get("data"), list) and payload["data"]:
        row = payload["data"][0] if isinstance(payload["data"][0], dict) else payload

    username = str(row.get("username") or "").lstrip("@")
    ig_id = row.get("user_id") or row.get("id")
    return {
        "user_id": ig_id,
        "display_name": row.get("name") or username or "Instagram",
        "profile_url": f"https://www.instagram.com/{username}" if username else None,
        "instagram_business_account_id": ig_id,
        "account_type": row.get("account_type"),
        "avatar_url": row.get("profile_picture_url"),
        "needs_page": False,
    }


def refresh_access_token(token: str) -> dict[str, Any]:
    """Facebook long-lived exchange."""
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": _meta_app_id(),
        "client_secret": _meta_app_secret(),
        "fb_exchange_token": token,
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(FB_TOKEN_URL, params=params)
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error") or {}
        msg = err.get("message") if isinstance(err, dict) else None
        raise RuntimeError(str(msg or res.text or "meta_refresh_failed"))
    return payload


def refresh_instagram_token(token: str) -> dict[str, Any]:
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(
            IG_REFRESH_URL,
            params={"grant_type": "ig_refresh_token", "access_token": token},
        )
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error") or {}
        msg = err.get("message") if isinstance(err, dict) else None
        raise RuntimeError(str(msg or res.text or "instagram_refresh_failed"))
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
            "Redirect to Instagram to authorize your professional account.",
            self.default_scopes,
        )

    def complete_from_tokens(
        self, spec: ProviderSpec, *, token_payload: dict[str, Any], user: dict[str, Any], scopes: str
    ) -> AdapterResult:
        del spec
        scope_raw = token_payload.get("scope") or scopes or ""
        if isinstance(scope_raw, list):
            granted = [str(s).strip() for s in scope_raw if str(s).strip()]
        else:
            granted = [s.strip() for s in str(scope_raw).replace(" ", ",").split(",") if s.strip()]
        ig_id = user.get("instagram_business_account_id") or user.get("user_id")
        if not ig_id:
            return AdapterResult(
                ok=False, status=S.needs_permission, mode=MODE_LIVE,
                message="Instagram did not return a professional account. Use a Business or Creator account.",
                last_error="no_instagram_business_account",
                transitions=(S.connecting.value, S.needs_permission.value),
                metadata={"granted_scopes": granted, "open_id": ""},
            )
        return AdapterResult(
            ok=True, status=S.authorized_read_only, mode=MODE_LIVE,
            message="Instagram connected with professional account read access.",
            capabilities=("insights_read", "profile_read"),
            verified=True, expires_at=token_expiry(token_payload),
            transitions=(S.connecting.value, S.authorized_read_only.value),
            metadata={
                "open_id": str(ig_id),
                "display_name": user.get("display_name"),
                "profile_url": user.get("profile_url"),
                "granted_scopes": granted,
                "avatar_url": user.get("avatar_url"),
                "account_type": user.get("account_type"),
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
