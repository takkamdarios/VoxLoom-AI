"""Celery worker entry — queues for LoomCircle, media, delivery, and scheduled actions."""

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "voxloom",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.agent_jobs", "app.tasks.scheduled_actions"],
)
celery_app.conf.update(
    task_default_queue="ai",
    task_routes={
        "app.tasks.agent_jobs.*": {"queue": "ai"},
        "app.tasks.scheduled_actions.*": {"queue": "delivery"},
        "app.tasks.ai.*": {"queue": "ai"},
        "app.tasks.media.*": {"queue": "media"},
        "app.tasks.delivery.*": {"queue": "delivery"},
    },
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.default_timezone,
    enable_utc=True,
)
