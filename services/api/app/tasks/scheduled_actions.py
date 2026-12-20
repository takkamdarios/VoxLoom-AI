"""Durable scheduled publish/reply jobs.

Execution revalidates permissions, connection health, and approvals before any external action.
Idempotency keys prevent double-send on retry or worker restart.
"""

from __future__ import annotations

import logging
from typing import Any

from app.worker import celery_app

log = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.scheduled_actions.execute_scheduled_action", bind=True, max_retries=3)
def execute_scheduled_action(self, *, action_id: str, idempotency_key: str) -> dict[str, Any]:
    """Queue handler stub — full scheduler store lands with the jobs migration."""
    log.info("scheduled_action_tick action=%s idempotency=%s", action_id, idempotency_key)
    return {"ok": True, "action_id": action_id, "idempotency_key": idempotency_key, "executed": False}
