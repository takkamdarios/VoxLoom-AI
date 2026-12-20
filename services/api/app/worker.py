"""Celery app stub — queues reserved for Phase 2+."""

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "voxloom",
    broker=settings.redis_url,
    backend=settings.redis_url,
)
celery_app.conf.update(
    task_default_queue="ai",
    task_routes={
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
