"""Reusable Ayrshare HTTP client.

Base URL: https://api.ayrshare.com/api/
Tenant operations require Profile-Key. Operator profile admin uses the API key alone.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

HTTP_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
TRUSTED_BASE = "https://api.ayrshare.com/api"


class AyrshareNotConfiguredError(RuntimeError):
    """Operator has not configured AYRSHARE_API_KEY — no network I/O performed."""


class AyrshareAPIError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: int | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.payload = payload or {}


def configured() -> bool:
    settings = get_settings()
    return bool((settings.ayrshare_api_key or "").strip())


def get_ayrshare_client() -> AyrshareClient:
    if not configured():
        raise AyrshareNotConfiguredError("ayrshare_not_configured")
    return AyrshareClient()


class AyrshareClient:
    """Synchronous httpx client matching the rest of the VoxLoom provider stack."""

    def __init__(self, *, api_key: str | None = None, base_url: str | None = None) -> None:
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.ayrshare_api_key).strip()
        if not self.api_key:
            raise AyrshareNotConfiguredError("ayrshare_not_configured")
        raw_base = (base_url if base_url is not None else settings.ayrshare_api_base).rstrip("/")
        # Only allow the documented Ayrshare host (SSRF protection).
        if not raw_base.startswith(TRUSTED_BASE):
            raw_base = TRUSTED_BASE
        self.base_url = raw_base
        self._timeout = HTTP_TIMEOUT

    def _headers(self, profile_key: str | None = None, correlation_id: str | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Request-Id": correlation_id or str(uuid.uuid4()),
        }
        if profile_key:
            headers["Profile-Key"] = profile_key
        return headers

    def request(
        self,
        method: str,
        path: str,
        *,
        profile_key: str | None = None,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        require_profile: bool = False,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        if require_profile and not (profile_key or "").strip():
            raise ValueError("Missing workspace profile key — refusing primary-profile fallback")
        url = f"{self.base_url}/{path.lstrip('/')}"
        with httpx.Client(timeout=self._timeout, follow_redirects=False, verify=True) as client:
            response = client.request(
                method.upper(),
                url,
                headers=self._headers(profile_key, correlation_id),
                json=json,
                params=params,
            )
        return self._parse(response)

    def profile_request(
        self,
        method: str,
        path: str,
        profile_key: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return self.request(method, path, profile_key=profile_key, require_profile=True, **kwargs)

    def operator_request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        """Primary-profile / account administration (no Profile-Key)."""
        return self.request(method, path, profile_key=None, require_profile=False, **kwargs)

    def _parse(self, response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {"raw": payload}

        code = payload.get("code") if isinstance(payload.get("code"), int) else None
        status = str(payload.get("status") or "").lower()
        message = str(payload.get("message") or payload.get("error") or response.reason_phrase or "ayrshare_error")

        if response.status_code >= 400 or status == "error":
            logger.info(
                "ayrshare_error status=%s code=%s path=%s",
                response.status_code,
                code,
                response.request.url.path if response.request else "?",
            )
            raise AyrshareAPIError(
                message[:300],
                status_code=response.status_code,
                code=code,
                payload=payload,
            )
        return payload

    # ── Profiles ──────────────────────────────────────────────────────────

    def create_profile(self, title: str, **extra: Any) -> dict[str, Any]:
        body = {"title": title, **extra}
        return self.operator_request("POST", "profiles", json=body)

    def get_profiles(self, *, ref_id: str | None = None, include: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if ref_id:
            params["refId"] = ref_id
        if include:
            params["include"] = include
        return self.operator_request("GET", "profiles", params=params or None)

    def get_user(self, profile_key: str) -> dict[str, Any]:
        return self.profile_request("GET", "user", profile_key)

    # ── Link sessions (replaces deprecated generateJWT) ───────────────────

    def create_link_session(self, profile_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.profile_request("POST", "profiles/link-sessions", profile_key, json=payload)

    def get_link_session(self, profile_key: str, session_id: str) -> dict[str, Any]:
        return self.profile_request("GET", f"profiles/link-sessions/{session_id}", profile_key)

    def delete_link_session(self, profile_key: str, session_id: str) -> dict[str, Any]:
        return self.profile_request("DELETE", f"profiles/link-sessions/{session_id}", profile_key)

    def unlink_social(self, profile_key: str, platform: str, linked_account_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"platform": platform}
        if linked_account_id:
            body["linkedAccountId"] = linked_account_id
        return self.profile_request("DELETE", "profiles/social", profile_key, json=body)

    # ── Publishing / analytics / comments ─────────────────────────────────

    def validate_post(self, profile_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.profile_request("POST", "validate/post", profile_key, json=payload)

    def create_post(self, profile_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.profile_request("POST", "post", profile_key, json=payload)

    def analytics_social(self, profile_key: str, platforms: list[str]) -> dict[str, Any]:
        return self.profile_request("POST", "analytics/social", profile_key, json={"platforms": platforms})

    def analytics_post(self, profile_key: str, post_id: str, platforms: list[str]) -> dict[str, Any]:
        return self.profile_request(
            "POST", "analytics/post", profile_key, json={"id": post_id, "platforms": platforms}
        )

    def history(self, profile_key: str, platform: str) -> dict[str, Any]:
        return self.profile_request("GET", f"history/{platform}", profile_key)

    def get_comments(self, profile_key: str, post_id: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.profile_request("GET", f"comments/{post_id}", profile_key, params=params)

    def reply_comment(
        self, profile_key: str, comment_id: str, platforms: list[str], comment: str
    ) -> dict[str, Any]:
        return self.profile_request(
            "POST",
            f"comments/reply/{comment_id}",
            profile_key,
            json={"platforms": platforms, "comment": comment},
        )

    def register_webhook(self, action: str, url: str, secret: str) -> dict[str, Any]:
        return self.operator_request(
            "POST", "hook/webhook", json={"action": action, "url": url, "secret": secret}
        )

    def ping(self) -> dict[str, Any]:
        """Measurable auth check — GET /user on primary profile (no Profile-Key)."""
        return self.operator_request("GET", "user")
