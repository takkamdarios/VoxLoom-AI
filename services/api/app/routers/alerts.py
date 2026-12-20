from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.alert import Alert
from app.models.user import User
from app.security import get_current_user
from app.tenancy import workspace_from_header

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: uuid.UUID | None
    category: str
    severity: str
    title: str
    body: str | None
    href: str | None
    fingerprint: str
    read_at: datetime | None
    acknowledged_at: datetime | None
    metadata: dict
    qa_run_id: str | None
    created_at: datetime | None


class AlertIdsIn(BaseModel):
    ids: list[uuid.UUID] = Field(default_factory=list, max_length=500)
    all: bool = False  # mark-read only: every unread alert visible to the caller


class AlertUpdateOut(BaseModel):
    updated: int
    unread: int


class UnreadCountOut(BaseModel):
    unread: int
    by_category: dict[str, int]


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _to_out(a: Alert) -> AlertOut:
    return AlertOut(
        id=a.id, workspace_id=a.workspace_id, user_id=a.user_id, category=a.category, severity=a.severity,
        title=a.title, body=a.body, href=a.href, fingerprint=a.fingerprint, read_at=_utc(a.read_at),
        acknowledged_at=_utc(a.acknowledged_at), metadata=dict(a.metadata_json or {}), qa_run_id=a.qa_run_id,
        created_at=_utc(a.created_at),
    )


def _visible(db: Session, workspace_id: uuid.UUID, user: User):
    return db.query(Alert).filter(
        Alert.workspace_id == workspace_id, or_(Alert.user_id == user.id, Alert.user_id.is_(None))
    )


@router.get("", response_model=list[AlertOut])
def list_alerts(
    unread: bool = Query(False, description="Only alerts that have not been read"),
    category: str | None = None,
    severity: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> list[AlertOut]:
    workspace, _ = ctx
    q = _visible(db, workspace.id, user)
    if unread:
        q = q.filter(Alert.read_at.is_(None))
    if category:
        q = q.filter(Alert.category == category)
    if severity:
        q = q.filter(Alert.severity == severity)
    rows = q.order_by(Alert.created_at.desc(), Alert.id).offset(offset).limit(limit).all()
    return [_to_out(a) for a in rows]


@router.get("/unread-count", response_model=UnreadCountOut)
def unread_count(
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> UnreadCountOut:
    workspace, _ = ctx
    rows = _visible(db, workspace.id, user).filter(Alert.read_at.is_(None)).all()
    by_category: dict[str, int] = {}
    for a in rows:
        by_category[a.category] = by_category.get(a.category, 0) + 1
    return UnreadCountOut(unread=len(rows), by_category=by_category)


def _unread_total(db: Session, workspace_id: uuid.UUID, user: User) -> int:
    return _visible(db, workspace_id, user).filter(Alert.read_at.is_(None)).count()


@router.post("/mark-read", response_model=AlertUpdateOut)
def mark_read(
    body: AlertIdsIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> AlertUpdateOut:
    workspace, _ = ctx
    q = _visible(db, workspace.id, user).filter(Alert.read_at.is_(None))
    if not body.all:
        if not body.ids:
            return AlertUpdateOut(updated=0, unread=_unread_total(db, workspace.id, user))
        q = q.filter(Alert.id.in_(body.ids))
    now = datetime.now(UTC)
    rows = q.all()
    for a in rows:
        a.read_at = now
    db.commit()
    return AlertUpdateOut(updated=len(rows), unread=_unread_total(db, workspace.id, user))


@router.post("/acknowledge", response_model=AlertUpdateOut)
def acknowledge(
    body: AlertIdsIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> AlertUpdateOut:
    workspace, _ = ctx
    if not body.ids:
        return AlertUpdateOut(updated=0, unread=_unread_total(db, workspace.id, user))
    now = datetime.now(UTC)
    rows = (
        _visible(db, workspace.id, user)
        .filter(Alert.id.in_(body.ids), Alert.acknowledged_at.is_(None))
        .all()
    )
    for a in rows:
        a.acknowledged_at = now
        if a.read_at is None:  # acknowledging implies it has been seen
            a.read_at = now
    db.commit()
    return AlertUpdateOut(updated=len(rows), unread=_unread_total(db, workspace.id, user))
