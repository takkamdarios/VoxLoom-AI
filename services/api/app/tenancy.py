from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.user import Membership, Role, User, Workspace
from app.security import get_current_user


def require_workspace_membership(
    workspace_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> tuple[Workspace, Membership]:
    membership = (
        db.query(Membership)
        .filter(Membership.workspace_id == workspace_id, Membership.user_id == user.id)
        .first()
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    return workspace, membership


def workspace_from_header(
    x_workspace_id: uuid.UUID = Header(..., alias="X-Workspace-Id"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> tuple[Workspace, Membership]:
    return require_workspace_membership(x_workspace_id, db, user)


def assert_role(membership: Membership, allowed: set[Role]) -> None:
    if membership.role not in allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
