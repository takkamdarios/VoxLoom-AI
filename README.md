# VoxLoom AI

Multi-tenant AI social-media operating system and virtual digital marketing agency.

**Product name:** VoxLoom AI (exact spelling). Brand mark: Signal Beacon (logo option 05).

## Stack

- **Frontend:** Next.js (App Router) + React + TypeScript + Tailwind CSS
- **Backend:** FastAPI + SQLAlchemy + Alembic + Pydantic
- **Database:** PostgreSQL (+ pgvector when enabled)
- **Jobs:** Redis + Celery
- **Media:** S3-compatible storage (MinIO locally) + FFmpeg worker
- **Local runtime:** Docker Compose

## Quick start (Windows PowerShell)

```powershell
Copy-Item .env.example .env
pnpm install
docker compose -f infra/compose/docker-compose.yml up -d postgres redis minio
cd services/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed
uvicorn app.main:app --reload --host 0.0.0.0 --port 8010
```

In another terminal:

```powershell
pnpm --filter @voxloom/web dev
```

- Web: http://localhost:3010
- API docs: http://localhost:8010/docs
- Health: http://localhost:8010/health

Default seed login (local/demo only): `demo@example.com` / `demo-password-change-me`

## Documentation

See `docs/STATUS.md` for implementation progress and `docs/` for architecture, security, privacy, integrations, and test plan.

## Honesty rules

Live connectors, publishing, and paid AI calls stay **disconnected / mock** until credentials and authorization are verified. Demo metrics live only in the labeled DEMO workspace.
