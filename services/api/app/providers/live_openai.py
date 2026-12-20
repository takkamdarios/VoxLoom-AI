"""Live OpenAI adapter — verifies OPENAI_API_KEY against the Models API."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec
from app.services.provider_creds import get_cred

HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


def _api_key() -> str:
    return get_cred("OPENAI_API_KEY")


def _base_url() -> str:
    return (get_cred("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")


def verify_api_key() -> tuple[bool, str, str | None]:
    """Returns (ok, message, health_category)."""
    key = _api_key()
    if not key:
        return False, "OPENAI_API_KEY is not configured.", "auth_failure"
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            res = client.get(
                f"{_base_url()}/models",
                headers={"Authorization": f"Bearer {key}"},
            )
    except httpx.TimeoutException:
        return False, "OpenAI request timed out.", "timeout"
    except httpx.HTTPError as exc:
        return False, f"OpenAI network error: {exc.__class__.__name__}", "network"

    if res.status_code in (401, 403):
        return False, "OpenAI rejected the API key.", "auth_failure"
    if res.status_code == 429:
        return False, "OpenAI rate limit reached.", "rate_limit"
    if res.status_code >= 500:
        return False, f"OpenAI server error ({res.status_code}).", "network"
    if res.status_code >= 400:
        return False, f"OpenAI returned HTTP {res.status_code}.", "network"
    return True, "OpenAI API key verified.", "ok"


class OpenAILiveAdapter:
    mode = MODE_LIVE
    requires_oauth = False

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        ok, message, category = verify_api_key()
        if not ok:
            return AdapterResult(
                ok=False,
                status=S.failed,
                mode=self.mode,
                message=message,
                last_error=message,
                transitions=(S.connecting.value, S.failed.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True,
            status=S.verified_write,
            mode=self.mode,
            message="OpenAI connected. Text generation and embeddings are available.",
            capabilities=tuple(spec.mock_capabilities),
            verified=True,
            encrypted_token_ref="enc:env:OPENAI_API_KEY",
            transitions=(S.connecting.value, S.verified_write.value),
            metadata={"provider": "openai", "checked_at": datetime.now(UTC).isoformat()},
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        ok, message, category = verify_api_key()
        if not ok:
            status = S.expired if category == "auth_failure" else S.failed
            return AdapterResult(
                ok=False, status=status, mode=self.mode, message=message, last_error=message,
                capabilities=snapshot.capabilities, transitions=(snapshot.status.value, status.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message=message,
            capabilities=snapshot.capabilities, verified=True,
            transitions=(snapshot.status.value,),
            metadata={"health_category": "ok"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="OpenAI disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )
