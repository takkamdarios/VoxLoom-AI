from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.schemas import DemoMetricsOut, OverviewOut, WorkspaceOut
from app.services.demo_metrics import compute_demo_metrics
from app.agents.registry import expected_agent_count
from app.db import get_db
from app.models.agent import AgentTask, TaskStatus
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.tenancy import workspace_from_header

router = APIRouter(tags=["metrics"])


@router.get("/metrics/demo", response_model=DemoMetricsOut)
def demo_metrics(ctx=Depends(workspace_from_header)) -> DemoMetricsOut:
    workspace, _ = ctx
    if not workspace.is_demo:
        raise HTTPException(
            status_code=403,
            detail="Demo metrics are only available on the labeled DEMO workspace",
        )
    return DemoMetricsOut(**compute_demo_metrics())


@router.get("/overview", response_model=OverviewOut)
def overview(db: Session = Depends(get_db), ctx=Depends(workspace_from_header)) -> OverviewOut:
    workspace, membership = ctx
    open_tasks = (
        db.query(func.count(AgentTask.id))
        .filter(
            AgentTask.workspace_id == workspace.id,
            AgentTask.status.in_(
                [TaskStatus.queued, TaskStatus.running, TaskStatus.waiting_for_human, TaskStatus.needs_revision]
            ),
        )
        .scalar()
        or 0
    )
    demo = DemoMetricsOut(**compute_demo_metrics()) if workspace.is_demo else None
    return OverviewOut(
        workspace=WorkspaceOut(
            id=workspace.id,
            name=workspace.name,
            slug=workspace.slug,
            timezone=workspace.timezone,
            is_demo=workspace.is_demo,
            role=membership.role.value,
        ),
        agent_count=expected_agent_count(),
        open_tasks=int(open_tasks),
        demo_metrics=demo,
        connection_summary={
            "tiktok": "disconnected",
            "instagram": "disconnected",
            "youtube": "disconnected",
            "openai": "disconnected",
            "whatsapp": "disconnected",
        },
    )
