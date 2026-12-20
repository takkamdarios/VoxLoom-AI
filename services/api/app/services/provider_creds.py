"""Workspace-scoped provider credentials + request-local resolution (UI over env)."""

from __future__ import annotations

import os
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Iterator

from sqlalchemy.orm import Session

from app.models.provider_credential import WorkspaceProviderCredential
from app.providers.base import PROVIDER_INDEX
from app.services import token_vault

# Active credential bag for the current request (adapters read via get_cred).
_active: ContextVar[dict[str, str] | None] = ContextVar("voxloom_provider_creds", default=None)

_ENV_ALIASES: dict[str, tuple[str, ...]] = {
    "GOOGLE_CLIENT_ID": ("YOUTUBE_CLIENT_ID",),
    "GOOGLE_CLIENT_SECRET": ("YOUTUBE_CLIENT_SECRET",),
    "INSTAGRAM_APP_ID": ("META_APP_ID",),
    "INSTAGRAM_APP_SECRET": ("META_APP_SECRET",),
    "WHATSAPP_ACCESS_TOKEN": ("WHATSAPP_BUSINESS_TOKEN",),
    "SMTP_USERNAME": ("SMTP_USER",),
}


@dataclass(frozen=True)
class CredField:
    key: str
    label: str
    secret: bool = True
    placeholder: str = ""


# Influencer-facing Configure fields only (BYOK). Social cards stay Connect-only.
PROVIDER_FIELDS: dict[str, tuple[CredField, ...]] = {
    "tiktok": (),
    "instagram": (),
    "facebook": (),
    "youtube": (),
    "chatgpt": (),
    "openai": (CredField("OPENAI_API_KEY", "API Key", secret=True, placeholder="sk-…"),),
    "local_ai": (CredField("LOCAL_AI_BASE_URL", "Base URL", secret=False, placeholder="http://127.0.0.1:11434"),),
    "runway": (CredField("RUNWAY_API_KEY", "API Key", secret=True),),
    "ffmpeg": (CredField("FFMPEG_PATH", "FFmpeg path", secret=False, placeholder="ffmpeg"),),
    "whatsapp": (
        CredField("WHATSAPP_ACCESS_TOKEN", "Access token", secret=True),
        CredField("WHATSAPP_PHONE_NUMBER_ID", "Phone number ID", secret=False),
    ),
    "email": (
        CredField("SMTP_HOST", "SMTP host", secret=False),
        CredField("SMTP_USERNAME", "Username", secret=False),
        CredField("SMTP_PASSWORD", "Password", secret=True),
        CredField("SMTP_PORT", "Port", secret=False, placeholder="587"),
    ),
    "in_app": (),
}

# Workspace owner/admin: paste VoxLoom's platform OAuth app once so creators only click Connect.
PLATFORM_OAUTH_FIELDS: dict[str, tuple[CredField, ...]] = {
    "tiktok": (
        CredField("TIKTOK_CLIENT_KEY", "TikTok Client Key", secret=False, placeholder="From TikTok for Developers"),
        CredField("TIKTOK_CLIENT_SECRET", "TikTok Client Secret", secret=True),
    ),
    "instagram": (
        CredField("INSTAGRAM_APP_ID", "Instagram App ID", secret=False, placeholder="Meta → Instagram → Business login"),
        CredField("INSTAGRAM_APP_SECRET", "Instagram App Secret", secret=True),
    ),
    "facebook": (
        CredField("META_APP_ID", "Meta App ID", secret=False, placeholder="developers.facebook.com"),
        CredField("META_APP_SECRET", "Meta App Secret", secret=True),
    ),
    "youtube": (
        CredField("GOOGLE_CLIENT_ID", "Google Client ID", secret=False, placeholder="Google Cloud → OAuth client"),
        CredField("GOOGLE_CLIENT_SECRET", "Google Client Secret", secret=True),
    ),
}

# Social Login Kit / Meta / Google client apps — creators never fill these; owners may via Platform setup.
OAUTH_PLATFORM_PROVIDERS = frozenset({"tiktok", "instagram", "facebook", "youtube"})


def field_schema(provider_key: str) -> list[dict[str, Any]]:
    """Influencer-facing schema only (empty for social OAuth)."""
    return [
        {"key": f.key, "label": f.label, "secret": f.secret, "placeholder": f.placeholder}
        for f in PROVIDER_FIELDS.get(provider_key, ())
    ]


def platform_oauth_schema(provider_key: str) -> list[dict[str, Any]]:
    return [
        {"key": f.key, "label": f.label, "secret": f.secret, "placeholder": f.placeholder}
        for f in PLATFORM_OAUTH_FIELDS.get(provider_key, ())
    ]


def required_keys(provider_key: str) -> tuple[str, ...]:
    spec = PROVIDER_INDEX.get(provider_key)
    if spec is None:
        return ()
    return tuple(spec.live_env)


def _env_value(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if value:
        return value
    for alias in _ENV_ALIASES.get(name, ()):
        value = (os.environ.get(alias) or "").strip()
        if value:
            return value
    return ""


def get_cred(name: str) -> str:
    """Resolve a credential: request workspace bag first, then process env."""
    bag = _active.get()
    if bag:
        value = (bag.get(name) or "").strip()
        if value:
            return value
        for alias in _ENV_ALIASES.get(name, ()):
            value = (bag.get(alias) or "").strip()
            if value:
                return value
    return _env_value(name)


@contextmanager
def bind_credentials(creds: dict[str, str] | None) -> Iterator[None]:
    token = _active.set(creds or None)
    try:
        yield
    finally:
        _active.reset(token)


def load_workspace_secrets(db: Session, workspace_id: uuid.UUID, provider_key: str) -> dict[str, str]:
    row = (
        db.query(WorkspaceProviderCredential)
        .filter(
            WorkspaceProviderCredential.workspace_id == workspace_id,
            WorkspaceProviderCredential.provider_key == provider_key,
        )
        .first()
    )
    if row is None:
        return {}
    raw = token_vault.open_sealed(row.ciphertext)
    return {str(k): str(v) for k, v in raw.items() if isinstance(v, str) and v.strip()}


def resolve_credentials(db: Session, workspace_id: uuid.UUID, provider_key: str) -> dict[str, str]:
    """Workspace UI secrets override env for the same keys."""
    merged: dict[str, str] = {}
    for key in required_keys(provider_key):
        env_val = _env_value(key)
        if env_val:
            merged[key] = env_val
    workspace = load_workspace_secrets(db, workspace_id, provider_key)
    # Instagram Business Login can reuse a Meta app saved under Facebook when IG-specific keys are empty.
    if provider_key == "instagram":
        fb = load_workspace_secrets(db, workspace_id, "facebook")
        for k, v in fb.items():
            workspace.setdefault(k, v)
    merged.update(workspace)
    # Also keep optional extras (e.g. SMTP_PORT) from workspace bag.
    for k, v in workspace.items():
        merged[k] = v
    # Materialize alias targets so missing_live_credentials sees INSTAGRAM_* when only META_* exists.
    for canonical, aliases in _ENV_ALIASES.items():
        if (merged.get(canonical) or "").strip():
            continue
        for alias in aliases:
            alt = (merged.get(alias) or "").strip()
            if alt:
                merged[canonical] = alt
                break
    return merged


def missing_credentials(db: Session, workspace_id: uuid.UUID, provider_key: str) -> list[str]:
    resolved = resolve_credentials(db, workspace_id, provider_key)
    missing: list[str] = []
    for key in required_keys(provider_key):
        if not (resolved.get(key) or "").strip():
            # Treat alias satisfaction
            if any((resolved.get(a) or "").strip() for a in _ENV_ALIASES.get(key, ())):
                continue
            if _env_value(key):
                continue
            missing.append(key)
    return missing


def credentials_configured(db: Session, workspace_id: uuid.UUID, provider_key: str) -> bool:
    return not missing_credentials(db, workspace_id, provider_key)


def save_credentials(
    db: Session,
    workspace_id: uuid.UUID,
    provider_key: str,
    fields: dict[str, str],
    *,
    allow_platform_oauth: bool = False,
) -> WorkspaceProviderCredential:
    if allow_platform_oauth and provider_key in PLATFORM_OAUTH_FIELDS:
        allowed = {f.key for f in PLATFORM_OAUTH_FIELDS[provider_key]}
    else:
        allowed = {f.key for f in PROVIDER_FIELDS.get(provider_key, ())}
        if not allowed and provider_key != "in_app":
            # Fall back to live_env names if schema omitted
            allowed = set(required_keys(provider_key))
    cleaned: dict[str, str] = {}
    for key, value in fields.items():
        if key not in allowed:
            continue
        text = (value or "").strip()
        if text:
            cleaned[key] = text
    # Merge with existing so partial updates don't wipe secrets left blank in the form.
    existing = load_workspace_secrets(db, workspace_id, provider_key)
    merged = {**existing, **cleaned}
    if not merged:
        raise ValueError("no_credentials_provided")

    cipher = token_vault.seal(merged)
    row = (
        db.query(WorkspaceProviderCredential)
        .filter(
            WorkspaceProviderCredential.workspace_id == workspace_id,
            WorkspaceProviderCredential.provider_key == provider_key,
        )
        .first()
    )
    if row is None:
        row = WorkspaceProviderCredential(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            provider_key=provider_key,
            ciphertext=cipher,
            field_keys=sorted(merged.keys()),
        )
        db.add(row)
    else:
        row.ciphertext = cipher
        row.field_keys = sorted(merged.keys())
    db.flush()
    return row


def clear_credentials(db: Session, workspace_id: uuid.UUID, provider_key: str) -> None:
    db.query(WorkspaceProviderCredential).filter(
        WorkspaceProviderCredential.workspace_id == workspace_id,
        WorkspaceProviderCredential.provider_key == provider_key,
    ).delete()


def configured_field_keys(db: Session, workspace_id: uuid.UUID, provider_key: str) -> list[str]:
    row = (
        db.query(WorkspaceProviderCredential)
        .filter(
            WorkspaceProviderCredential.workspace_id == workspace_id,
            WorkspaceProviderCredential.provider_key == provider_key,
        )
        .first()
    )
    keys = list(row.field_keys or []) if row else []
    # Env-only configuration still counts as present for honesty flags.
    for key in required_keys(provider_key):
        if _env_value(key) and key not in keys:
            keys.append(key)
    return sorted(set(keys))
