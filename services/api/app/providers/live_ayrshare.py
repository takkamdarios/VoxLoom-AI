"""Optional Ayrshare aggregator adapter (STUB — operator opt-in, no purchase implied).

Ayrshare (https://www.ayrshare.com) is a paid social-posting aggregator. VoxLoom's primary path is the
operator's own TikTok / Meta / Google developer apps; Ayrshare is an optional alternative an operator may
enable. This module implements the shared adapter contract (``connect`` / ``test`` / ``refresh`` /
``disconnect``) plus the two Ayrshare-specific helpers below, and it makes NO network call unless

    AYRSHARE_ENABLED=true  AND  AYRSHARE_API_KEY is set

Config (all operator-level env / secret manager; never workspace-scoped):

* ``AYRSHARE_ENABLED``      master switch (default false)
* ``AYRSHARE_API_KEY``      account API key (Bearer)
* ``AYRSHARE_PRIVATE_KEY``  RSA private key PEM — either the PEM text (``\\n`` escapes ok) or a file path
* ``AYRSHARE_DOMAIN``       the integration ``domain`` Ayrshare issued with the Business plan

The adapter is intentionally NOT registered in ``providers.registry`` / the Connections catalog yet.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import httpx

from app.config import get_settings
from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec

HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)
GENERATE_JWT_PATH = "/profiles/generateJWT"


class AyrshareNotEnabledError(RuntimeError):
    """Raised instead of making a (paid) API call when the operator has not enabled Ayrshare."""


def load_private_key() -> str:
    """Return the PEM text from AYRSHARE_PRIVATE_KEY (inline PEM, or a path to a PEM file). '' if unusable."""
    raw = (get_settings().ayrshare_private_key or "").strip()
    if not raw:
        return ""
    if "BEGIN" in raw:
        return raw.replace("\\n", "\n")
    try:
        path = Path(raw).expanduser()
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return ""


def credentials_present() -> bool:
    """API key and private key both resolvable (says nothing about the enable switch)."""
    return bool((get_settings().ayrshare_api_key or "").strip() and load_private_key())


def available() -> bool:
    """Ayrshare may be used: explicitly enabled AND an API key is present."""
    settings = get_settings()
    return bool(settings.ayrshare_enabled and (settings.ayrshare_api_key or "").strip())


def jwt_ready() -> bool:
    """Profile-link (JWT) generation possible: enabled + API key + private key + domain."""
    settings = get_settings()
    return available() and bool(load_private_key()) and bool((settings.ayrshare_domain or "").strip())


def create_profile_jwt_url(
    profile_key: str,
    *,
    client_factory: Callable[..., httpx.Client] = httpx.Client,
) -> str:
    """Ask Ayrshare for a single-use link where the end user links their social accounts.

    ``POST {base}/profiles/generateJWT`` with ``Authorization: Bearer <API key>`` and
    ``{"domain", "privateKey", "profileKey"}`` -> ``{"url": ...}``.
    Raises :class:`AyrshareNotEnabledError` (no network I/O) unless :func:`jwt_ready` is true.
    """
    if not jwt_ready():
        raise AyrshareNotEnabledError("ayrshare_not_enabled")
    if not (profile_key or "").strip():
        raise ValueError("profile_key_required")
    settings = get_settings()
    body: dict[str, Any] = {
        "domain": settings.ayrshare_domain.strip(),
        "privateKey": load_private_key(),
        "profileKey": profile_key.strip(),
    }
    headers = {"Authorization": f"Bearer {settings.ayrshare_api_key.strip()}", "Content-Type": "application/json"}
    url = f"{settings.ayrshare_api_base.rstrip('/')}{GENERATE_JWT_PATH}"
    with client_factory(timeout=HTTP_TIMEOUT) as client:
        res = client.post(url, json=body, headers=headers)
    payload = res.json() if res.content else {}
    link = payload.get("url") if isinstance(payload, dict) else None
    if res.status_code >= 400 or not link:
        raise RuntimeError(str((payload or {}).get("message") or "ayrshare_jwt_failed")[:200])
    return str(link)


class AyrshareLiveAdapter:
    """Adapter-contract stub. Never calls Ayrshare from connect/test/refresh/disconnect."""

    mode = MODE_LIVE
    requires_oauth = False
    aggregator = True

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del spec, account_ref, simulate
        if not available():
            return AdapterResult(
                ok=False, status=S.unavailable, mode=self.mode,
                message="Ayrshare isn\u2019t enabled on this VoxLoom.",
                last_error="operator_config_required", transitions=(S.unavailable.value,),
                metadata={"aggregator": "ayrshare", "reason_code": "operator_config_required"},
            )
        return AdapterResult(
            ok=True, status=S.connecting, mode=self.mode,
            message="Open the Ayrshare link to connect your social accounts.",
            transitions=(S.connecting.value,),
            metadata={"aggregator": "ayrshare", "needs_profile_jwt_url": True},
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        return AdapterResult(
            ok=False, status=snapshot.status, mode=self.mode,
            message="Ayrshare health check is not implemented yet.",
            last_error="not_implemented", transitions=(snapshot.status.value,),
            metadata={"health_category": "stale", "aggregator": "ayrshare"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return AdapterResult(
            ok=False, status=snapshot.status, mode=self.mode,
            message="Ayrshare refresh is not implemented yet.",
            last_error="not_implemented", transitions=(snapshot.status.value,),
            metadata={"aggregator": "ayrshare"},
        )

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="Ayrshare disconnected locally.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
            metadata={"aggregator": "ayrshare"},
        )
