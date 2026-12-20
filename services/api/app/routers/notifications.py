from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.notification_preference import NotificationChannel, NotificationChannelPreference
from app.models.user import User
from app.security import get_current_user
from app.services.notification_delivery import normalize_e164
from app.tenancy import workspace_from_header

router = APIRouter(prefix="/notifications", tags=["notifications"])


class ChannelPreferenceOut(BaseModel):
    channel: str
    destination: str | None
    consent_at: datetime | None
    verified_at: datetime | None
    opted_out_at: datetime | None
    preferences: dict


class NotificationPreferencesOut(BaseModel):
    whatsapp: ChannelPreferenceOut | None


class WhatsAppPreferenceIn(BaseModel):
    phone_e164: str = Field(..., min_length=8, max_length=32)
    consent: bool
    preferences: dict = Field(default_factory=dict)


def _to_channel_out(row: NotificationChannelPreference) -> ChannelPreferenceOut:
    return ChannelPreferenceOut(
        channel=row.channel.value,
        destination=row.destination,
        consent_at=row.consent_at,
        verified_at=row.verified_at,
        opted_out_at=row.opted_out_at,
        preferences=row.preferences or {},
    )


@router.get("/preferences", response_model=NotificationPreferencesOut)
def get_preferences(
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> NotificationPreferencesOut:
    workspace, _ = ctx
    row = (
        db.query(NotificationChannelPreference)
        .filter(
            NotificationChannelPreference.workspace_id == workspace.id,
            NotificationChannelPreference.user_id == user.id,
            NotificationChannelPreference.channel == NotificationChannel.whatsapp,
        )
        .first()
    )
    return NotificationPreferencesOut(whatsapp=_to_channel_out(row) if row else None)


@router.put("/preferences/whatsapp", response_model=ChannelPreferenceOut)
def upsert_whatsapp_preference(
    body: WhatsAppPreferenceIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    user: User = Depends(get_current_user),
) -> ChannelPreferenceOut:
    workspace, _ = ctx
    try:
        phone = normalize_e164(body.phone_e164)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Phone must be E.164 format (e.g. +32470123456)",
        ) from exc
    if not body.consent:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Consent is required to store a WhatsApp notification number",
        )

    now = datetime.now(UTC)
    row = (
        db.query(NotificationChannelPreference)
        .filter(
            NotificationChannelPreference.workspace_id == workspace.id,
            NotificationChannelPreference.user_id == user.id,
            NotificationChannelPreference.channel == NotificationChannel.whatsapp,
        )
        .first()
    )
    if row is None:
        row = NotificationChannelPreference(
            id=uuid.uuid4(),
            workspace_id=workspace.id,
            user_id=user.id,
            channel=NotificationChannel.whatsapp,
        )
        db.add(row)

    row.destination = phone
    row.consent_at = now
    row.opted_out_at = None
    row.preferences = body.preferences or {}
    db.commit()
    db.refresh(row)
    return _to_channel_out(row)