# VoxLoom AI worker

Celery worker processes for AI, media, and delivery queues.

Phase 0/1: infrastructure reserved (Redis broker in Compose). Task modules land in Phase 2+.

```powershell
# After Redis is up and API venv is installed:
cd "D:\voxLoom AI\services\api"
.\.venv\Scripts\Activate.ps1
celery -A app.worker.celery_app worker -l info -Q ai,media,delivery
```

`EXTERNAL_WRITES_ENABLED` must remain `false` until connectors and approvals are verified.
