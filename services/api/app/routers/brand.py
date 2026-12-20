from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.brand import CreatorProfile, VocabularyRule
from app.models.user import Role
from app.schemas import (
    CreatorProfileIn,
    CreatorProfileOut,
    VocabCheckIn,
    VocabCheckOut,
    VocabHit,
    VocabularyRuleIn,
    VocabularyRuleOut,
)
from app.services.vocab import find_forbidden
from app.tenancy import assert_role, workspace_from_header

router = APIRouter(prefix="/brand", tags=["brand"])


@router.get("/profile", response_model=CreatorProfileOut | None)
def get_profile(db: Session = Depends(get_db), ctx=Depends(workspace_from_header)):
    workspace, _ = ctx
    row = (
        db.query(CreatorProfile)
        .filter(CreatorProfile.workspace_id == workspace.id, CreatorProfile.is_current.is_(True))
        .first()
    )
    return CreatorProfileOut.model_validate(row) if row else None


@router.put("/profile", response_model=CreatorProfileOut)
def upsert_profile(
    payload: CreatorProfileIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
):
    workspace, membership = ctx
    assert_role(membership, {Role.owner, Role.admin, Role.editor})
    current = (
        db.query(CreatorProfile)
        .filter(CreatorProfile.workspace_id == workspace.id, CreatorProfile.is_current.is_(True))
        .first()
    )
    next_version = (current.version + 1) if current else 1
    if current:
        current.is_current = False
    row = CreatorProfile(
        workspace_id=workspace.id,
        version=next_version,
        is_current=True,
        **payload.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return CreatorProfileOut.model_validate(row)


@router.get("/vocabulary", response_model=VocabularyRuleOut | None)
def get_vocab(db: Session = Depends(get_db), ctx=Depends(workspace_from_header)):
    workspace, _ = ctx
    row = (
        db.query(VocabularyRule)
        .filter(VocabularyRule.workspace_id == workspace.id, VocabularyRule.is_current.is_(True))
        .first()
    )
    return VocabularyRuleOut.model_validate(row) if row else None


@router.put("/vocabulary", response_model=VocabularyRuleOut)
def upsert_vocab(
    payload: VocabularyRuleIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
):
    workspace, membership = ctx
    assert_role(membership, {Role.owner, Role.admin, Role.editor})
    current = (
        db.query(VocabularyRule)
        .filter(VocabularyRule.workspace_id == workspace.id, VocabularyRule.is_current.is_(True))
        .first()
    )
    next_version = (current.version + 1) if current else 1
    if current:
        current.is_current = False
    row = VocabularyRule(
        workspace_id=workspace.id,
        version=next_version,
        is_current=True,
        **payload.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return VocabularyRuleOut.model_validate(row)


@router.post("/vocabulary/check", response_model=VocabCheckOut)
def check_vocab(
    payload: VocabCheckIn,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
):
    workspace, _ = ctx
    row = (
        db.query(VocabularyRule)
        .filter(VocabularyRule.workspace_id == workspace.id, VocabularyRule.is_current.is_(True))
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="No vocabulary rules configured")
    hits = find_forbidden(payload.text, row.forbidden_words or [], row.replacements or {})
    return VocabCheckOut(ok=len(hits) == 0, hits=[VocabHit(**h) for h in hits])
