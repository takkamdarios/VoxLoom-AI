"""Dispatch OAuth authorize / exchange / identity / refresh / revoke by provider."""

from __future__ import annotations

from typing import Any

from app.providers import live_meta, live_tiktok, live_youtube
from app.services.oauth import PkceMode

OAUTH_PROVIDERS = frozenset({"tiktok", "instagram", "facebook", "youtube"})


def pkce_mode_for(provider_key: str) -> PkceMode:
    if provider_key == "youtube":
        return "b64url_s256"
    # TikTok Login Kit Web uses CSRF `state` only (no PKCE in the official web guide).
    # Verified 2026-12-20 against https://developers.tiktok.com/doc/login-kit-web
    if provider_key == "tiktok":
        return "none"
    return "none"  # Meta / Instagram web server flows


def build_authorize_url(
    provider_key: str, *, redirect_uri: str, state: str, code_challenge: str, scopes: str
) -> str:
    if provider_key == "tiktok":
        return live_tiktok.build_authorize_url(
            redirect_uri=redirect_uri,
            state=state,
            code_challenge=code_challenge or None,
            scopes=scopes,
        )
    if provider_key == "instagram":
        return live_meta.build_instagram_authorize_url(
            redirect_uri=redirect_uri, state=state, scopes=scopes or live_meta.INSTAGRAM_SCOPES
        )
    if provider_key == "facebook":
        return live_meta.build_authorize_url(
            redirect_uri=redirect_uri, state=state, scopes=scopes, code_challenge=code_challenge
        )
    if provider_key == "youtube":
        return live_youtube.build_authorize_url(
            redirect_uri=redirect_uri, state=state, code_challenge=code_challenge, scopes=scopes
        )
    raise ValueError(f"unsupported_oauth_provider:{provider_key}")


def exchange_code(
    provider_key: str, *, code: str, redirect_uri: str, code_verifier: str
) -> dict[str, Any]:
    if provider_key == "tiktok":
        return live_tiktok.exchange_code(
            code=code, redirect_uri=redirect_uri, code_verifier=code_verifier or None
        )
    if provider_key == "instagram":
        return live_meta.exchange_instagram_code(code=code, redirect_uri=redirect_uri)
    if provider_key == "facebook":
        return live_meta.exchange_code(code=code, redirect_uri=redirect_uri, code_verifier=code_verifier)
    if provider_key == "youtube":
        return live_youtube.exchange_code(code=code, redirect_uri=redirect_uri, code_verifier=code_verifier)
    raise ValueError(f"unsupported_oauth_provider:{provider_key}")


def fetch_identity(provider_key: str, access_token: str) -> dict[str, Any]:
    if provider_key == "tiktok":
        return live_tiktok.fetch_user_info(access_token)
    if provider_key == "facebook":
        return live_meta.fetch_facebook_identity(access_token)
    if provider_key == "instagram":
        return live_meta.fetch_instagram_identity(access_token)
    if provider_key == "youtube":
        return live_youtube.fetch_channel(access_token)
    raise ValueError(f"unsupported_oauth_provider:{provider_key}")


def refresh_token(provider_key: str, secret: dict[str, Any]) -> dict[str, Any]:
    if provider_key == "tiktok":
        return live_tiktok.refresh_access_token(secret["refresh_token"])
    if provider_key == "instagram":
        return live_meta.refresh_instagram_token(secret["access_token"])
    if provider_key == "facebook":
        return live_meta.refresh_access_token(secret["access_token"])
    if provider_key == "youtube":
        return live_youtube.refresh_access_token(secret["refresh_token"])
    raise ValueError(f"unsupported_oauth_provider:{provider_key}")


def revoke_token(provider_key: str, token: str) -> None:
    if provider_key == "tiktok":
        live_tiktok.revoke_token(token)
    elif provider_key == "facebook":
        live_meta.revoke_token(token)
    elif provider_key == "instagram":
        # Instagram Login has no dedicated revoke; best-effort no-op (token expires / user disconnects in IG).
        return
    elif provider_key == "youtube":
        live_youtube.revoke_token(token)


def probe_identity(provider_key: str, access_token: str) -> None:
    fetch_identity(provider_key, access_token)


def account_ref_for(provider_key: str, identity: dict[str, Any], token_payload: dict[str, Any]) -> str:
    if provider_key == "tiktok":
        open_id = str(token_payload.get("open_id") or identity.get("open_id") or "unknown")
        return f"live:tiktok:{open_id}"
    if provider_key == "facebook":
        return f"live:facebook:{identity.get('page_id') or identity.get('user_id') or 'unknown'}"
    if provider_key == "instagram":
        return f"live:instagram:{identity.get('instagram_business_account_id') or identity.get('user_id') or 'unknown'}"
    if provider_key == "youtube":
        return f"live:youtube:{identity.get('channel_id') or 'unknown'}"
    return f"live:{provider_key}:unknown"


def token_expiry_for(provider_key: str, payload: dict[str, Any]):
    if provider_key == "tiktok":
        return live_tiktok.token_expiry(payload)
    if provider_key in {"instagram", "facebook"}:
        return live_meta.token_expiry(payload)
    if provider_key == "youtube":
        return live_youtube.token_expiry(payload)
    return None
