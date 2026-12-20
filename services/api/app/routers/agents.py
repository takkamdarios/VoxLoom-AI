from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.agent import AgentDefinition, AgentTask, TaskStatus
from app.schemas import AgentOut, AgentTaskOut
from app.tenancy import workspace_from_header

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentOut])
def list_agents(
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> list[AgentOut]:
    workspace, _ = ctx
    agents = db.query(AgentDefinition).order_by(AgentDefinition.sort_order.asc()).all()
    open_counts = dict(
        db.query(AgentTask.agent_key, func.count(AgentTask.id))
        .filter(
            AgentTask.workspace_id == workspace.id,
            AgentTask.status.in_(
                [
                    TaskStatus.queued,
                    TaskStatus.running,
                    TaskStatus.waiting_for_dependency,
                    TaskStatus.waiting_for_human,
                    TaskStatus.needs_revision,
                ]
            ),
        )
        .group_by(AgentTask.agent_key)
        .all()
    )
    out: list[AgentOut] = []
    for a in agents:
        item = AgentOut.model_validate(a)
        item.open_tasks = int(open_counts.get(a.agent_key, 0))
        item.runtime_status = "idle" if item.open_tasks == 0 else "waiting"
        out.append(item)
    return out


@router.get("/{agent_key}", response_model=AgentOut)
def get_agent(
    agent_key: str,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> AgentOut:
    workspace, _ = ctx
    agent = db.query(AgentDefinition).filter(AgentDefinition.agent_key == agent_key).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    open_tasks = (
        db.query(func.count(AgentTask.id))
        .filter(AgentTask.workspace_id == workspace.id, AgentTask.agent_key == agent_key)
        .scalar()
        or 0
    )
    item = AgentOut.model_validate(agent)
    item.open_tasks = int(open_tasks)
    return item


@router.get("/{agent_key}/tasks", response_model=list[AgentTaskOut])
def list_agent_tasks(
    agent_key: str,
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
) -> list[AgentTaskOut]:
    workspace, _ = ctx
    rows = (
        db.query(AgentTask)
        .filter(AgentTask.workspace_id == workspace.id, AgentTask.agent_key == agent_key)
        .order_by(AgentTask.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        AgentTaskOut(
            id=r.id,
            workspace_id=r.workspace_id,
            agent_key=r.agent_key,
            title=r.title,
            status=r.status.value,
            runtime_status=r.runtime_status.value,
            result_summary=r.result_summary,
            created_at=r.created_at,
        )
        for r in rows
    ]
