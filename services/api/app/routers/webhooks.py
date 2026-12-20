"""Inbound provider webhooks (Ayrshare)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.ayrshare.webhooks import ingest_webhook

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/ayrshare/{profile_reference}")
async def ayrshare_webhook(
    profile_reference: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw = await request.body()
    headers = {k: v for k, v in request.headers.items()}
    accepted, reason = ingest_webhook(
        db,
        profile_reference=profile_reference,
        raw_body=raw,
        headers=headers,
    )
    if not accepted and reason in {"invalid_signature", "unknown_profile", "invalid_json", "missing_hook_id"}:
        raise HTTPException(status_code=401 if reason == "invalid_signature" else 400, detail=reason)
    db.commit()
    return {"status": "ok", "reason": reason}
