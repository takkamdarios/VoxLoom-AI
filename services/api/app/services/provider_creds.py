"""Provider credential resolution.

Two tiers (see docs/SOCIAL_INTEGRATIONS.md):

* **Operator tier** — Ayrshare API key (social networks) and WhatsApp Business sender. Belong to the
  deployment operator (env / secret manager ONLY). Creators never enter Client ID/Secret for social.
* **BYOK tier** — OpenAI, Runway, SMTP, … keys a workspace may store (encrypted) from Connections.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Iterator

from sqlalchemy.orm import Session

from app.config import get_settings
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

# Reason codes surfaced by the API (never env var names for creators).
REASON_OPERATOR_CONFIG_REQUIRED = "operator_config_required"
REASON_USER_CONFIG_REQUIRED = "user_config_required"
REASON_ADAPTER_NOT_IMPLEMENTED = "adapter_not_implemented"

AVAILABILITY_AVAILABLE = "available"
AVAILABILITY_OPERATOR_CONFIG_REQUIRED = "operator_configuration_required"
AVAILABILITY_USER_CONFIG_REQUIRED = "user_configuration_required"
AVAILABILITY_ADAPTER_UNAVAILABLE = "adapter_unavailable"


@dataclass(frozen=True)
class CredField:
    key: str
    label: str
    secret: bool = True
    placeholder: str = ""


# Creator-facing Configure fields (BYOK) only. Social cards are Connect-only; their app credentials
# are operator-level (env / secret manager) and intentionally have NO UI schema anywhere.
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
    "whatsapp": (),
    "email": (
        CredField("SMTP_HOST", "SMTP host", secret=False),
        CredField("SMTP_USERNAME", "Username", secret=False),
        CredField("SMTP_PASSWORD", "Password", secret=True),
        CredField("SMTP_PORT", "Port", secret=False, placeholder="587"),
    ),
    "in_app": (),
}

# Social platforms via Ayrshare — operator AYRSHARE_API_KEY only (legacy name kept for imports).
OAUTH_PLATFORM_PROVIDERS = frozenset({"tiktok", "instagram", "facebook", "youtube"})
AYRSHARE_SOCIAL_PROVIDERS = OAUTH_PLATFORM_PROVIDERS
# Operator env only — creators configure WhatsApp delivery via notification preferences (phone).
OPERATOR_ENV_PROVIDERS = AYRSHARE_SOCIAL_PROVIDERS | frozenset({"whatsapp"})


def is_operator_provider(provider_key: str) -> bool:
    """True when the provider's app credentials are operator-level (env only, never workspace-scoped)."""
    return provider_key in OPERATOR_ENV_PROVIDERS


def field_schema(provider_key: str) -> list[dict[str, Any]]:
    """Creator-facing schema only (empty for social OAuth)."""
    return [
        {"key": f.key, "label": f.label, "secret": f.secret, "placeholder": f.placeholder}
        for f in PROVIDER_FIELDS.get(provider_key, ())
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
    """Resolve a credential: request-bound bag first, then process env."""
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


def operator_env_credentials(provider_key: str) -> dict[str, str]:
    """Operator-level credentials for a provider, read from process env only (aliases honoured)."""
    out: dict[str, str] = {}
    for key in required_keys(provider_key):
        value = _env_value(key)
        if value:
            out[key] = value
    return out


def operator_missing_credentials(provider_key: str) -> list[str]:
    """Env var names still unset for the operator (diagnostics only — never shown to creators)."""
    return [k for k in required_keys(provider_key) if not _env_value(k)]


def operator_credentials_configured(provider_key: str) -> bool:
    return bool(required_keys(provider_key)) and not operator_missing_credentials(provider_key)


def credential_config_version(provider_key: str) -> str:
    """Stable, non-reversible fingerprint of the operator app credentials in force.

    Stored on each authorization attempt so a callback that arrives after the operator rotated the
    app key/secret is rejected instead of being exchanged with different credentials.
    """
    material = "|".join(f"{k}={_env_value(k)}" for k in sorted(required_keys(provider_key)))
    key = get_settings().auth_secret.encode("utf-8")
    digest = hmac.new(key, f"{provider_key}|{material}".encode("utf-8"), hashlib.sha256).hexdigest()
    return digest[:32]


def load_workspace_secrets(db: Session, workspace_id: uuid.UUID, provider_key: str) -> dict[str, str]:
    if is_operator_provider(provider_key):
        return {}  # operator-only: legacy workspace-vault rows are ignored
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
    """Operator providers: env only. BYOK providers: workspace UI secrets override env for the same keys."""
    merged: dict[str, str] = {}
    for key in required_keys(provider_key):
        env_val = _env_value(key)
        if env_val:
            merged[key] = env_val
    if is_operator_provider(provider_key):
        # Materialize alias targets so INSTAGRAM_* is visible when only META_* is set (and vice versa).
        for canonical, aliases in _ENV_ALIASES.items():
            if (merged.get(canonical) or "").strip():
                continue
            for alias in aliases:
                alt = (merged.get(alias) or "").strip()
                if alt:
                    merged[canonical] = alt
                    break
        return merged
    workspace = load_workspace_secrets(db, workspace_id, provider_key)
    merged.update(workspace)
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
    if is_operator_provider(provider_key):
        return operator_missing_credentials(provider_key)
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
) -> WorkspaceProviderCredential:
    if is_operator_provider(provider_key):
        raise ValueError("operator_config_only")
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
    keys: list[str] = []
    if not is_operator_provider(provider_key):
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
