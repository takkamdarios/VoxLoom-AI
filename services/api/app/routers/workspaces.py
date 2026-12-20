from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.user import User
from app.routers.auth import _workspaces_for_user
from app.schemas import WorkspaceOut
from app.security import get_current_user

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[WorkspaceOut]:
    return _workspaces_for_user(db, user)
