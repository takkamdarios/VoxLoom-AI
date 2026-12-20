"""Guards for outbound notification channels (WhatsApp, email)."""

from __future__ import annotations

import os
import re

from app.config import get_settings

_E164 = re.compile(r"^\+[1-9]\d{6,14}$")


def normalize_e164(phone: str) -> str:
    raw = (phone or "").strip().replace(" ", "").replace("-", "")
    if not _E164.match(raw):
        raise ValueError("invalid_e164")
    return raw


def whatsapp_send_permitted(*, test_flag: bool = False) -> bool:
    """Real WhatsApp API sends require external writes and an explicit test opt-in."""
    settings = get_settings()
    if not settings.external_writes_enabled:
        return False
    if not test_flag:
        return False
    return os.environ.get("VOXLOOM_WHATSAPP_SEND_TEST", "").strip().lower() in {"1", "true", "yes"}