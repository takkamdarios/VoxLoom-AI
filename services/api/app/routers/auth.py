from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.user import Membership, Role, SessionToken, User, Workspace
from app.schemas import (
    EmailChangeIn,
    LocaleUpdateIn,
    LoginIn,
    MeOut,
    PasswordChangeIn,
    ProfileUpdateIn,
    RegisterIn,
    UserOut,
    WorkspaceOut,
)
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


@router.patch("/me/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserOut:
    fields = payload.model_fields_set
    if payload.display_name is not None:
        name = payload.display_name.strip()
        if not name:
            raise HTTPException(status_code=422, detail="display_name must not be blank")
        user.display_name = name
    if payload.locale is not None:
        user.locale = payload.locale
    if "timezone" in fields:
        if payload.timezone is None:
            user.timezone = None  # explicit null clears the personal timezone
        else:
            try:
                ZoneInfo(payload.timezone)
            except (ZoneInfoNotFoundError, ValueError, OSError):
                raise HTTPException(status_code=422, detail=f"Unknown timezone '{payload.timezone}'")
            user.timezone = payload.timezone
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/me/password")
def change_password(
    payload: PasswordChangeIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    voxloom_session: str | None = Cookie(default=None),
) -> dict:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="New password must differ from the current password")
    user.password_hash = hash_password(payload.new_password)
    db.add(user)

    revoked = 0
    if payload.revoke_other_sessions:
        current_hash = hash_token(voxloom_session) if voxloom_session else None
        now = datetime.now(UTC)
        others = (
            db.query(SessionToken)
            .filter(SessionToken.user_id == user.id, SessionToken.revoked_at.is_(None))
            .all()
        )
        for row in others:
            if row.token_hash != current_hash:
                row.revoked_at = now
                revoked += 1
    db.commit()
    return {"ok": True, "revoked_other_sessions": revoked}


@router.post("/me/email")
def change_email(payload: EmailChangeIn, user: User = Depends(get_current_user)) -> dict:
    # No mailer/SMTP is configured, so a verification email cannot be sent. Never change the
    # address without verification.
    raise HTTPException(
        status_code=501,
        detail={
            "code": "BLOCKED_EXTERNAL",
            "message": (
                "Email change requires sending a verification email, but no mailer (SMTP) is configured. "
                "No change was made."
            ),
            "missing_credentials": ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"],
        },
    )
