"""Celery task package — import side-effects register tasks on the shared app."""

from app.tasks import agent_jobs, scheduled_actions  # noqa: F401

__all__ = ["agent_jobs", "scheduled_actions"]
