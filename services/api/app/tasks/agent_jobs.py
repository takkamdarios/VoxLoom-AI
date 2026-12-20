"""Background agent / LoomCircle jobs (Celery).

v1 executes agent turns inline in the request path (`agent_runtime.execute_agent_turn`).
These tasks exist so a worker process can pick up deferred work once the queue is enabled.
"""

from __future__ import annotations

import logging
from typing import Any

from app.worker import celery_app

log = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.agent_jobs.run_agent_turn", bind=True, max_retries=2)
def run_agent_turn(self, *, workspace_id: str, conversation_id: str, agent_key: str, message_id: str) -> dict[str, Any]:
    """Placeholder queue entry — real deferred execution wires through agent_runtime."""
    log.info(
        "agent_turn_queued workspace=%s conversation=%s agent=%s message=%s",
        workspace_id,
        conversation_id,
        agent_key,
        message_id,
    )
    return {
        "ok": True,
        "deferred": True,
        "workspace_id": workspace_id,
        "conversation_id": conversation_id,
        "agent_key": agent_key,
        "message_id": message_id,
    }
