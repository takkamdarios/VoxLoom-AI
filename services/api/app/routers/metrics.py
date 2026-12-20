from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agents.registry import expected_agent_count
from app.db import get_db
from app.models.agent import AgentTask, TaskStatus
from app.schemas import DemoMetricsOut, OverviewOut, WorkspaceOut
from app.services.connections import connection_summary
from app.services.demo_metrics import compute_demo_metrics
from app.tenancy import workspace_from_header

router = APIRouter(tags=["metrics"])

RangeKey = Literal["today", "7d", "30d", "90d", "custom"]


def _range_bounds(range_key: RangeKey, tz_name: str) -> tuple[datetime, datetime]:
    """UTC bounds for overview filters (AUD-06). Timezone name reserved for future local-day cuts."""
    del tz_name
    now = datetime.now(UTC)
    if range_key == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif range_key == "7d":
        start = now - timedelta(days=7)
    elif range_key == "90d":
        start = now - timedelta(days=90)
    else:
        # 30d and custom (until custom from/to are persisted server-side)
        start = now - timedelta(days=30)
    return start, now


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
def overview(
    db: Session = Depends(get_db),
    ctx=Depends(workspace_from_header),
    range: RangeKey = Query(default="30d", alias="range"),
    platform: list[str] | None = Query(default=None),
    compare: bool = Query(default=False),
) -> OverviewOut:
    """Overview with typed filter contract (AUD-06).

    Filters affect open-task window and connection summary platform subset.
    Demo metrics remain the fixed baseline when the workspace is demo; compare
    is echoed for clients that render a prior-period chrome (no fabricated deltas).
    """
    workspace, membership = ctx
    start, end = _range_bounds(range, workspace.timezone)
    platforms = [p.lower() for p in (platform or []) if p.strip()]

    open_q = db.query(func.count(AgentTask.id)).filter(
        AgentTask.workspace_id == workspace.id,
        AgentTask.status.in_(
            [TaskStatus.queued, TaskStatus.running, TaskStatus.waiting_for_human, TaskStatus.needs_revision]
        ),
        AgentTask.created_at >= start,
        AgentTask.created_at <= end,
    )
    open_tasks = open_q.scalar() or 0

    summary = connection_summary(db, workspace.id)
    if platforms:
        summary = {k: v for k, v in summary.items() if k in platforms}

    demo = DemoMetricsOut(**compute_demo_metrics()) if workspace.is_demo else None
    # compare is accepted and validated so URL chips match server contract; no invented prior KPIs.
    _ = compare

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
        connection_summary=summary,
    )
