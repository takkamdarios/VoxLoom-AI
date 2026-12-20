from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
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

RangeKey = Literal["today", "7d", "30d", "custom", "90d"]

_OPEN_STATUSES = (
    TaskStatus.queued,
    TaskStatus.running,
    TaskStatus.waiting_for_human,
    TaskStatus.needs_revision,
)


def _parse_bound(value: str, *, end_of_day: bool) -> datetime:
    text = value.strip()
    if not text:
        raise ValueError("empty")
    try:
        if len(text) <= 10:
            d = date.fromisoformat(text[:10])
            if end_of_day:
                return datetime.combine(d, time(23, 59, 59, 999999), tzinfo=UTC)
            return datetime.combine(d, time(0, 0, 0), tzinfo=UTC)
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except ValueError as exc:
        raise ValueError("invalid_iso") from exc


def resolve_overview_bounds(
    range_key: RangeKey,
    *,
    from_param: str | None,
    to_param: str | None,
    tz_name: str,
) -> tuple[datetime, datetime]:
    """UTC bounds for overview filters (AUD-06)."""
    del tz_name
    now = datetime.now(UTC)
    if range_key == "custom":
        if not (from_param and to_param):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="range=custom requires both from and to (ISO dates)",
            )
        try:
            start = _parse_bound(from_param, end_of_day=False)
            end = _parse_bound(to_param, end_of_day=True)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="from and to must be valid ISO dates",
            ) from exc
        if end < start:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid range: to must be on or after from",
            )
        return start, end

    if range_key == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif range_key == "7d":
        start = now - timedelta(days=7)
    elif range_key == "90d":
        start = now - timedelta(days=90)
    else:
        start = now - timedelta(days=30)
    return start, now


def count_open_tasks(db: Session, workspace_id, start: datetime, end: datetime) -> int:
    return (
        db.query(func.count(AgentTask.id))
        .filter(
            AgentTask.workspace_id == workspace_id,
            AgentTask.status.in_(_OPEN_STATUSES),
            AgentTask.created_at >= start,
            AgentTask.created_at <= end,
        )
        .scalar()
        or 0
    )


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
    from_param: str | None = Query(default=None, alias="from"),
    to_param: str | None = Query(default=None, alias="to"),
    platform: list[str] | None = Query(default=None),
    compare: bool = Query(default=False),
) -> OverviewOut:
    """Overview with typed filter contract (AUD-06).

    Filters affect open-task window and connection summary platform subset.
    Demo metrics remain the fixed baseline when the workspace is demo.
    """
    workspace, membership = ctx
    start, end = resolve_overview_bounds(
        range, from_param=from_param, to_param=to_param, tz_name=workspace.timezone
    )
    platforms = [p.lower() for p in (platform or []) if p.strip()]

    open_tasks = count_open_tasks(db, workspace.id, start, end)

    prior_open_tasks: int | None = None
    prior_start: datetime | None = None
    prior_end: datetime | None = None
    if compare:
        length = end - start
        prior_end = start
        prior_start = start - length
        prior_open_tasks = count_open_tasks(db, workspace.id, prior_start, prior_end)

    summary = connection_summary(db, workspace.id)
    if platforms:
        summary = {k: v for k, v in summary.items() if k in platforms}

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
        prior_open_tasks=prior_open_tasks,
        period_start=start,
        period_end=end,
        prior_period_start=prior_start,
        prior_period_end=prior_end,
        demo_metrics=demo,
        connection_summary=summary,
    )