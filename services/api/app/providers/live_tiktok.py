"""Live TikTok Login Kit adapter (OAuth v2 + owned-data read scopes).

Authorize: https://www.tiktok.com/v2/auth/authorize/
Token:     https://open.tiktokapis.com/v2/oauth/token/
User info: https://open.tiktokapis.com/v2/user/info/
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec
from app.services.provider_creds import get_cred

AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
USER_INFO_URL = "https://open.tiktokapis.com/v2/user/info/"
REVOKE_URL = "https://open.tiktokapis.com/v2/oauth/revoke/"

# Read-only first. user.info.profile unlocks username; posting scopes omitted until EXTERNAL_WRITES_ENABLED.
DEFAULT_SCOPES = "user.info.basic,user.info.profile,video.list"

HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


def _client_key() -> str:
    return get_cred("TIKTOK_CLIENT_KEY")


def _client_secret() -> str:
    return get_cred("TIKTOK_CLIENT_SECRET")


def credentials_configured() -> bool:
    return bool(_client_key() and _client_secret())


def build_authorize_url(
    *,
    redirect_uri: str,
    state: str,
    code_challenge: str | None = None,
    scopes: str = DEFAULT_SCOPES,
) -> str:
    """TikTok Login Kit Web (https://developers.tiktok.com/doc/login-kit-web).

    Web flow requires client_key, scope, redirect_uri, state, response_type=code.
    PKCE (code_challenge) is optional for web; include only when a verifier was created
    (desktop/sandbox flows). Production web redirects must be HTTPS.
    """
    params: dict[str, str] = {
        "client_key": _client_key(),
        "response_type": "code",
        "scope": scopes,
        "redirect_uri": redirect_uri,
        "state": state,
    }
    if code_challenge:
        params["code_challenge"] = code_challenge
        params["code_challenge_method"] = "S256"
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(
    *,
    code: str,
    redirect_uri: str,
    code_verifier: str | None = None,
) -> dict[str, Any]:
    data: dict[str, str] = {
        "client_key": _client_key(),
        "client_secret": _client_secret(),
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }
    if code_verifier:
        data["code_verifier"] = code_verifier
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.post(TOKEN_URL, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error_description") or payload.get("error") or res.text or "token_exchange_failed"
        raise RuntimeError(str(err))
    return payload


def refresh_access_token(refresh_token: str) -> dict[str, Any]:
    data = {
        "client_key": _client_key(),
        "client_secret": _client_secret(),
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.post(TOKEN_URL, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    payload = res.json() if res.content else {}
    if res.status_code >= 400 or "access_token" not in payload:
        err = payload.get("error_description") or payload.get("error") or res.text or "refresh_failed"
        raise RuntimeError(str(err))
    return payload


def revoke_token(token: str) -> None:
    data = {
        "client_key": _client_key(),
        "client_secret": _client_secret(),
        "token": token,
    }
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        client.post(REVOKE_URL, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})


def fetch_user_info(access_token: str) -> dict[str, Any]:
    fields = "open_id,union_id,avatar_url,display_name,username"
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        res = client.get(
            USER_INFO_URL,
            params={"fields": fields},
            headers={"Authorization": f"Bearer {access_token}"},
        )
    payload = res.json() if res.content else {}
    if res.status_code >= 400:
        err = (payload.get("error") or {}).get("message") if isinstance(payload.get("error"), dict) else payload
        raise RuntimeError(str(err or res.text or "user_info_failed"))
    data = payload.get("data") or {}
    user = data.get("user") if isinstance(data, dict) else None
    return user if isinstance(user, dict) else (data if isinstance(data, dict) else {})


def profile_url_for(user: dict[str, Any]) -> str | None:
    username = (user.get("username") or "").strip().lstrip("@")
    if username:
        return f"https://www.tiktok.com/@{username}"
    return None


def token_expiry(payload: dict[str, Any]) -> datetime | None:
    seconds = payload.get("expires_in")
    if not isinstance(seconds, (int, float)) or seconds <= 0:
        return None
    return datetime.now(UTC) + timedelta(seconds=int(seconds))


class TikTokLiveAdapter:
    """Lifecycle after tokens exist. Authorization redirect is handled by the connections router."""

    mode = MODE_LIVE
    requires_oauth = True
    default_scopes = DEFAULT_SCOPES

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        # OAuth providers leave the row in `connecting` until the callback completes.
        del account_ref, simulate
        return AdapterResult(
            ok=True,
            status=S.connecting,
            mode=self.mode,
            message="Redirect to TikTok to authorize read access.",
            transitions=(S.connecting.value,),
            metadata={"oauth": "pending", "scopes": self.default_scopes},
        )

    def complete_from_tokens(
        self,
        spec: ProviderSpec,
        *,
        token_payload: dict[str, Any],
        user: dict[str, Any],
        scopes: str,
    ) -> AdapterResult:
        open_id = str(token_payload.get("open_id") or user.get("open_id") or "")
        display = (user.get("display_name") or user.get("username") or "TikTok").strip() or "TikTok"
        granted = [s.strip() for s in (token_payload.get("scope") or scopes or "").split(",") if s.strip()]
        # Map granted scopes → capabilities honestly.
        capabilities: list[str] = []
        if "video.list" in granted or "video.list" in scopes:
            capabilities.append("analytics_read")
        if "user.info.basic" in granted or "user.info.basic" in scopes:
            capabilities.append("profile_read")
        # comments_read is catalog-advertised for mock; live only if a comments scope exists later.
        profile = profile_url_for(user)
        return AdapterResult(
            ok=True,
            status=S.authorized_read_only,
            mode=self.mode,
            message="TikTok connected with read-only scopes.",
            capabilities=tuple(capabilities) or ("profile_read",),
            verified=True,
            expires_at=token_expiry(token_payload),
            transitions=(S.connecting.value, S.authorized_read_only.value),
            metadata={
                "open_id": open_id,
                "display_name": display,
                "profile_url": profile,
                "granted_scopes": granted,
                "avatar_url": user.get("avatar_url"),
            },
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        if snapshot.status not in (S.authorized_read_only, S.verified_write):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message=f"Account is {snapshot.status.value}; reconnect to retry.",
                last_error=snapshot.last_error, transitions=(snapshot.status.value,),
                metadata={"health_category": "auth_failure"},
            )
        # Token probe is done in the router (needs vault). Here we signal "needs_token_probe".
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode,
            message="TikTok session looks valid.",
            capabilities=snapshot.capabilities, verified=True,
            transitions=(snapshot.status.value,),
            metadata={"health_category": "ok", "needs_token_probe": True},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        if snapshot.status not in (S.authorized_read_only, S.verified_write, S.expired):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message=f"Cannot refresh an account that is {snapshot.status.value}.",
                transitions=(snapshot.status.value,),
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode,
            message="TikTok token refresh requested.",
            capabilities=snapshot.capabilities,
            transitions=(snapshot.status.value,),
            metadata={"needs_token_refresh": True},
        )

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="TikTok disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
            metadata={"needs_token_revoke": True},
        )
