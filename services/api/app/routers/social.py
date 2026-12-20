"""Social publishing / analytics / comments via Ayrshare (authorized workspace ops)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.user import Role
from app.services.ayrshare.client import AyrshareAPIError, AyrshareNotConfiguredError, get_ayrshare_client
from app.services.ayrshare.platforms import is_ayrshare_social
from app.services.ayrshare.profiles import require_profile_key
from app.services.ayrshare.publishing import publish_approved
from app.tenancy import assert_role, workspace_from_header

router = APIRouter(prefix="/social", tags=["social"])

MUTATE_ROLES = {Role.owner, Role.admin, Role.editor}


class PublishIn(BaseModel):
    caption: str = Field(min_length=1, max_length=5000)
    platforms: list[str] = Field(min_length=1)
    media_urls: list[str] = Field(default_factory=list)
    linked_account_ids: dict[str, str] | None = None
    idempotency_key: str | None = None
    schedule_date_utc: str | None = None
    you_tube_options: dict[str, Any] | None = None
    validate_only: bool = False


@router.post("/publish")
def publish_post(
    body: PublishIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> dict[str, Any]:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    from app.config import get_settings

    if not get_settings().external_writes_enabled and not body.validate_only:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "BLOCKED_EXTERNAL",
                "reason_code": "external_writes_disabled",
                "message": "External publishing is disabled on this install.",
            },
        )
    try:
        return publish_approved(
            db,
            workspace_id=workspace.id,
            caption=body.caption,
            platforms=body.platforms,
            media_urls=body.media_urls or None,
            linked_account_ids=body.linked_account_ids,
            idempotency_key=body.idempotency_key,
            schedule_date_utc=body.schedule_date_utc,
            you_tube_options=body.you_tube_options,
            validate_only=body.validate_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AyrshareNotConfiguredError:
        raise HTTPException(
            status_code=503,
            detail={"code": "BLOCKED_EXTERNAL", "reason_code": "operator_config_required", "message": "Social publishing isn’t available."},
        ) from None
    except AyrshareAPIError as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "PROVIDER_ERROR", "message": "Publication could not be completed."},
        ) from exc


class AnalyticsIn(BaseModel):
    platforms: list[str] = Field(min_length=1)


@router.post("/analytics")
def social_analytics(
    body: AnalyticsIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> dict[str, Any]:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    for p in body.platforms:
        if not is_ayrshare_social(p):
            raise HTTPException(status_code=422, detail=f"unsupported_platform:{p}")
    try:
        _, profile_key = require_profile_key(db, workspace.id)
        return get_ayrshare_client().analytics_social(profile_key, body.platforms)
    except (AyrshareAPIError, AyrshareNotConfiguredError) as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "PROVIDER_ERROR", "message": "Analytics are temporarily unavailable."},
        ) from exc


class CommentsQuery(BaseModel):
    post_id: str
    platform: str | None = None
    search_platform_id: bool = False


@router.post("/comments")
def get_comments(
    body: CommentsQuery,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> dict[str, Any]:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    try:
        _, profile_key = require_profile_key(db, workspace.id)
        params: dict[str, Any] = {}
        if body.search_platform_id:
            params["searchPlatformId"] = "true"
        if body.platform:
            params["platform"] = body.platform
        return get_ayrshare_client().get_comments(profile_key, body.post_id, params or None)
    except (AyrshareAPIError, AyrshareNotConfiguredError) as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "PROVIDER_ERROR", "message": "Comments are temporarily unavailable."},
        ) from exc


class ReplyIn(BaseModel):
    comment_id: str
    platform: str
    comment: str = Field(min_length=1, max_length=2000)


@router.post("/comments/reply")
def reply_to_comment(
    body: ReplyIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> dict[str, Any]:
    workspace, membership = ctx
    assert_role(membership, MUTATE_ROLES)
    from app.config import get_settings

    if not get_settings().external_writes_enabled:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "BLOCKED_EXTERNAL",
                "reason_code": "external_writes_disabled",
                "message": "External replies are disabled on this install.",
            },
        )
    try:
        _, profile_key = require_profile_key(db, workspace.id)
        return get_ayrshare_client().reply_comment(
            profile_key, body.comment_id, [body.platform], body.comment
        )
    except (AyrshareAPIError, AyrshareNotConfiguredError) as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "PROVIDER_ERROR", "message": "Reply could not be sent."},
        ) from exc
