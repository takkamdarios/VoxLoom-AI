from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models.agent import AgentTask, TaskStatus


@pytest.fixture()
def auth(client, demo_user):
    res = client.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
    assert res.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _task(db, ws_id, created_at: datetime, status: TaskStatus = TaskStatus.queued) -> None:
    db.add(
        AgentTask(
            id=uuid.uuid4(),
            workspace_id=ws_id,
            agent_key="radar",
            title="Synthetic",
            status=status,
            created_at=created_at,
        )
    )


def test_overview_custom_range_requires_bounds(client, auth):
    assert client.get("/overview?range=custom", headers=auth).status_code == 422
    assert client.get("/overview?range=custom&from=2025-01-10", headers=auth).status_code == 422


def test_overview_custom_range_counts_open_tasks(client, auth, db_session, demo_user):
    ws = demo_user["workspace"].id
    base = datetime(2025, 6, 1, 12, 0, tzinfo=UTC)
    _task(db_session, ws, base - timedelta(days=2), TaskStatus.queued)
    _task(db_session, ws, base + timedelta(days=1), TaskStatus.running)
    _task(db_session, ws, base + timedelta(days=3), TaskStatus.succeeded)
    _task(db_session, ws, base + timedelta(days=10), TaskStatus.queued)
    db_session.commit()

    res = client.get(
        "/overview?range=custom&from=2025-06-01&to=2025-06-05",
        headers=auth,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["open_tasks"] == 1
    assert body["period_start"].startswith("2025-06-01")
    assert body["period_end"].startswith("2025-06-05")
    assert body["prior_open_tasks"] is None


def test_overview_compare_prior_period_math(client, auth, db_session, demo_user):
    ws = demo_user["workspace"].id
    current_start = datetime(2025, 6, 10, 0, 0, tzinfo=UTC)
    current_mid = datetime(2025, 6, 12, 0, 0, tzinfo=UTC)
    prior_mid = datetime(2025, 6, 7, 12, 0, tzinfo=UTC)
    outside = datetime(2025, 5, 20, 0, 0, tzinfo=UTC)

    _task(db_session, ws, current_mid, TaskStatus.queued)
    _task(db_session, ws, prior_mid, TaskStatus.waiting_for_human)
    _task(db_session, ws, outside, TaskStatus.queued)
    db_session.commit()

    res = client.get(
        "/overview?range=custom&from=2025-06-10&to=2025-06-14&compare=true",
        headers=auth,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["open_tasks"] == 1
    assert body["prior_open_tasks"] == 1
    assert body["prior_period_end"].startswith("2025-06-10")
    assert body["prior_period_start"].startswith("2025-06-0")