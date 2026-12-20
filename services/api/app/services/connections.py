"""Helpers shared by the connections router and the overview summary."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.connection import ConnectionAccount, ConnectionStatus
from app.providers import PROVIDERS


def _sort_key(row: ConnectionAccount) -> datetime:
    ts = row.updated_at or row.created_at or datetime.min.replace(tzinfo=UTC)
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def connection_summary(db: Session, workspace_id: uuid.UUID) -> dict[str, str]:
    """provider_key -> honest status for every known provider.

    Providers without a row are `disconnected`. If several accounts exist for a provider the
    most recently updated one is reported; statuses are never merged or upgraded.
    """
    rows = db.query(ConnectionAccount).filter(ConnectionAccount.workspace_id == workspace_id).all()
    latest: dict[str, ConnectionAccount] = {}
    for row in sorted(rows, key=_sort_key):
        latest[row.provider_key.value] = row
    return {
        spec.key: (latest[spec.key].status.value if spec.key in latest else ConnectionStatus.disconnected.value)
        for spec in PROVIDERS
    }
