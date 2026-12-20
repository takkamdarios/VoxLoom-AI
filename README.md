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

Register a new account from the UI, or use the local owner account created for development:

- Email: `owner@example.com`
- Password: `owner-change-me`

(No demo metrics workspace is seeded by default.)

Optional disposable fixtures (never for normal startup):

```powershell
pnpm db:seed -- --with-demo
# or isolated QA:
pnpm qa:seed -- --run-id qa_local_1 --confirm-test-environment
pnpm qa:purge -- --run-id qa_local_1 --confirm-test-environment
pnpm qa:verify-clean
```

## Documentation

See `docs/STATUS.md` for implementation progress and `docs/QA_*` for the War Room / Connections QA sprint evidence.

## Honesty rules

Live connectors, publishing, and paid AI calls stay **disconnected / mock** until credentials and authorization are verified. Mock connections are labeled TEST ONLY and never counted as live success. Demo/QA metrics exist only inside explicitly seeded disposable workspaces.
