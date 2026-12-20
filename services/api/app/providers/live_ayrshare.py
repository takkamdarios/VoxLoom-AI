"""Ayrshare operator helpers (ping / diagnostics).

Social Connect uses Link Sessions via ``services.ayrshare`` — not deprecated generateJWT.
This module retains thin compatibility helpers used by diagnostics and legacy tests.
"""

from __future__ import annotations

from typing import Any

from app.providers.live_ayrshare_social import AyrshareSocialAdapter
from app.services.ayrshare.client import (
    AyrshareAPIError,
    AyrshareNotConfiguredError,
    configured,
    get_ayrshare_client,
)

# Re-export for older imports / tests.
AyrshareLiveAdapter = AyrshareSocialAdapter
AyrshareNotEnabledError = AyrshareNotConfiguredError


def credentials_present() -> bool:
    return configured()


def available() -> bool:
    return configured()


def jwt_ready() -> bool:
    """Deprecated: Link Sessions replace JWT. Always False."""
    return False


def load_private_key() -> str:
    """Deprecated — private keys are no longer required for linking."""
    return ""


def create_profile_jwt_url(*_args: Any, **_kwargs: Any) -> str:
    raise AyrshareNotEnabledError(
        "generateJWT is deprecated; use Ayrshare Link Sessions (POST /profiles/link-sessions)"
    )


def ping() -> dict[str, Any]:
    """Operator ping: authenticated GET /user against the primary Ayrshare profile."""
    client = get_ayrshare_client()
    return client.ping()


def operator_status() -> dict[str, Any]:
    if not configured():
        return {
            "configured": False,
            "authenticated": False,
            "link_mode": None,
            "message": "Set AYRSHARE_API_KEY to enable social connections.",
        }
    from app.config import get_settings

    settings = get_settings()
    try:
        user = ping()
        return {
            "configured": True,
            "authenticated": True,
            "link_mode": settings.ayrshare_link_mode,
            "active_social": user.get("activeSocialAccounts") or [],
            "message": "Ayrshare API authentication verified.",
        }
    except (AyrshareAPIError, AyrshareNotConfiguredError) as exc:
        return {
            "configured": True,
            "authenticated": False,
            "link_mode": settings.ayrshare_link_mode,
            "message": str(exc)[:200],
        }
