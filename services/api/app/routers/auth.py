from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.user import Membership, Role, SessionToken, User, Workspace
from app.schemas import LocaleUpdateIn, LoginIn, MeOut, RegisterIn, UserOut, WorkspaceOut
from app.security import create_session, get_current_user, hash_password, hash_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "workspace"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _workspaces_for_user(db: Session, user: User) -> list[WorkspaceOut]:
    memberships = db.query(Membership).filter(Membership.user_id == user.id).all()
    workspaces: list[WorkspaceOut] = []
    for m in memberships:
        ws = db.get(Workspace, m.workspace_id)
        if ws:
            workspaces.append(
                WorkspaceOut(
                    id=ws.id,
                    name=ws.name,
                    slug=ws.slug,
                    timezone=ws.timezone,
                    is_demo=ws.is_demo,
                    role=m.role.value,
                )
            )
    return workspaces


def _set_session_cookie(response: Response, raw: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw,
        httponly=True,
        secure=settings.session_secure,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/register", response_model=MeOut)
def register(payload: RegisterIn, response: Response, db: Session = Depends(get_db)) -> MeOut:
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        locale=payload.locale,
    )
    workspace = Workspace(
        name=payload.workspace_name,
        slug=_slugify(payload.workspace_name),
        timezone=payload.timezone or get_settings().default_timezone,
        is_demo=False,
    )
    db.add(user)
    db.add(workspace)
    db.flush()
    db.add(Membership(workspace_id=workspace.id, user_id=user.id, role=Role.owner))
    db.commit()
    db.refresh(user)

    raw, _ = create_session(db, user)
    _set_session_cookie(response, raw)
    return MeOut(user=UserOut.model_validate(user), workspaces=_workspaces_for_user(db, user))


@router.post("/login", response_model=MeOut)
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)) -> MeOut:
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    raw, _ = create_session(db, user)
    _set_session_cookie(response, raw)
    return MeOut(user=UserOut.model_validate(user), workspaces=_workspaces_for_user(db, user))


@router.post("/logout")
def logout(
    response: Response,
    db: Session = Depends(get_db),
    voxloom_session: str | None = Cookie(default=None),
) -> dict:
    settings = get_settings()
    if voxloom_session:
        row = db.query(SessionToken).filter(SessionToken.token_hash == hash_token(voxloom_session)).first()
        if row and row.revoked_at is None:
            row.revoked_at = datetime.now(UTC)
            db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    return {"ok": True}


@router.get("/me", response_model=MeOut)
def me(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> MeOut:
    return MeOut(user=UserOut.model_validate(user), workspaces=_workspaces_for_user(db, user))


@router.patch("/me/locale", response_model=UserOut)
def update_locale(
    payload: LocaleUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserOut:
    user.locale = payload.locale
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
