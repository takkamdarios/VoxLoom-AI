"""Alert emission helpers. Alerts never carry secrets: callers pass human-readable text only."""

from __future__ import annotations

import hashlib
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.alert import SEVERITIES, Alert
from app.models.user import Membership

logger = logging.getLogger(__name__)


def make_fingerprint(*parts: Any) -> str:
    raw = "|".join("" if p is None else str(p) for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]


def emit_alert(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    category: str,
    severity: str = "info",
    title: str,
    body: str | None = None,
    href: str | None = None,
    fingerprint: str | None = None,
    user_id: uuid.UUID | None = None,
    fanout: bool = True,
    metadata: dict | None = None,
    qa_run_id: str | None = None,
    commit: bool = False,
) -> list[Alert]:
    """Create an alert, de-duplicated by fingerprint.

    * ``user_id`` set: a single alert for that recipient.
    * ``user_id`` None and ``fanout`` True: one copy per workspace member (independent read state).
    * ``user_id`` None and ``fanout`` False: a single shared row (``user_id`` NULL) visible to all members.

    A recipient that already has an *unread and unacknowledged* alert with the same fingerprint gets no
    new row (the existing one is returned instead), so repeated failures don't flood the inbox.
    """
    if severity not in SEVERITIES:
        raise ValueError(f"severity must be one of {SEVERITIES}")
    fp = fingerprint or make_fingerprint(category, title, href)

    if user_id is not None:
        recipients: list[uuid.UUID | None] = [user_id]
    elif fanout:
        recipients = [
            m.user_id for m in db.query(Membership).filter(Membership.workspace_id == workspace_id).all()
        ]
    else:
        recipients = [None]

    out: list[Alert] = []
    for recipient in recipients:
        query = db.query(Alert).filter(
            Alert.workspace_id == workspace_id,
            Alert.fingerprint == fp,
            Alert.read_at.is_(None),
            Alert.acknowledged_at.is_(None),
        )
        query = query.filter(Alert.user_id.is_(None)) if recipient is None else query.filter(
            Alert.user_id == recipient
        )
        existing = query.first()
        if existing is not None:
            out.append(existing)
            continue
        alert = Alert(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            user_id=recipient,
            category=category[:48],
            severity=severity,
            title=title[:200],
            body=body,
            href=href[:500] if href else None,
            fingerprint=fp,
            metadata_json=dict(metadata or {}),
            qa_run_id=qa_run_id,
        )
        db.add(alert)
        out.append(alert)
    db.flush()
    if commit:
        db.commit()
    return out


def safe_emit_alert(db: Session, **kwargs: Any) -> None:
    """Best-effort emit: commits on success, rolls back and logs on any failure; never raises."""
    try:
        emit_alert(db, commit=True, **kwargs)
    except Exception:  # noqa: BLE001 - alerts must never break the primary operation
        db.rollback()
        logger.warning("alert emission failed", exc_info=True)
