# Getting started

This guide gets a **local** VoxLoom AI stack running on Windows (PowerShell).  
You will end with: login working, 35 agents seeded, API docs open, web UI on port **3010**.

## What you need

| Requirement | Notes |
|-------------|--------|
| Node.js 20+ + **pnpm** | Frontend monorepo |
| Python 3.11+ | FastAPI API |
| Docker Desktop | Postgres + Redis (+ MinIO if available) |
| ~4 GB free RAM | Comfortable local run |

Optional: GitHub CLI if you contribute PRs.

## Mental model (30 seconds)

```text
Browser  →  Next.js (:3010)  →  /api rewrite  →  FastAPI (:8010 or :8011)
                                              →  Postgres (:5433)
                                              →  Redis (:6380)
```

- Cookies stay on the web origin; the browser never talks to FastAPI directly in normal use.
- If Windows leaves a **ghost listener** on 8010, run the API on **8011** and set `VOXLOOM_API_PROXY_ORIGIN`.

## 1. Clone and configure

```powershell
cd "D:\voxLoom AI"   # or your clone path
Copy-Item .env.example .env
pnpm install
```

Edit `.env` only if ports or passwords differ. Dummy values in `.env.example` are intentional — **never commit real secrets**.

For the Next.js proxy, also ensure `apps/web/.env.local` points at the API you will start:

```env
NEXT_PUBLIC_API_URL=/api
VOXLOOM_API_PROXY_ORIGIN=http://127.0.0.1:8010
NEXT_PUBLIC_SESSION_COOKIE=voxloom_session
```

(`scripts/dev-up.ps1` writes this file for you.)

## 2. Start databases

```powershell
docker compose -f infra/compose/docker-compose.yml up -d postgres redis
```

| Service | Host port | Expected |
|---------|-----------|----------|
| Postgres | `5433` | healthy |
| Redis | `6380` | healthy |
| MinIO | `9000` | optional; may be blocked by registry auth |

Check:

```powershell
docker compose -f infra/compose/docker-compose.yml ps
```

## 3. API (FastAPI)

```powershell
cd services/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

- `seed` bootstraps **35 agents** and a local **owner** account.
- Demo metrics workspace is **off by default** (honest empty dashboard).

### Prefer the helper script

From repo root (after venv + deps exist):

```powershell
powershell -File scripts\dev-up.ps1
```

It picks **8010** or **8011**, updates `apps/web/.env.local`, and starts the API.

### Confirm API

| Check | URL |
|-------|-----|
| Health | http://127.0.0.1:8010/health |
| OpenAPI | http://127.0.0.1:8010/docs |

Replace `8010` with `8011` if that is what you started.

## 4. Web (Next.js)

New terminal, repo root:

```powershell
# Only if API is on 8011:
# $env:VOXLOOM_API_PROXY_ORIGIN="http://127.0.0.1:8011"

pnpm --filter @voxloom/web dev
```

Open **http://localhost:3010**

### First login

| Field | Value |
|-------|--------|
| Email | `owner@example.com` |
| Password | `owner-change-me` |

Or register a new account from the UI. There is **no** default demo-metrics workspace unless you opt in (see below).

## 5. Smoke checklist (5 minutes)

Do these once after setup:

1. Login succeeds and lands on **Overview**.  
2. Sidebar opens **War Room**, **Connections**, **Agents**, **Permissions**, **Alerts**.  
3. **Agents** lists 35 profiles.  
4. **Connections** lists providers as disconnected; **Connect** without credentials stays **blocked** (expected).  
5. API `/health` returns 200.

If any step fails, jump to [Troubleshooting](#troubleshooting).

## Optional: disposable fixtures

Use only in throwaway / QA databases — **not** for everyday development.

```powershell
pnpm db:seed -- --with-demo
pnpm qa:seed -- --run-id qa_local_1 --confirm-test-environment
pnpm qa:purge -- --run-id qa_local_1 --confirm-test-environment
pnpm qa:verify-clean
```

## Run tests

```powershell
# API
cd services/api
.\.venv\Scripts\Activate.ps1
python -m pytest -q

# Web
cd ..\..\apps\web
pnpm exec vitest run
```

More detail: [TEST_PLAN.md](./TEST_PLAN.md).

## Troubleshooting

### Blank page / login loops / “Network Error”

1. Confirm API `/health` is **200**.  
2. Confirm `VOXLOOM_API_PROXY_ORIGIN` matches the API port.  
3. Restart the Next.js dev server after changing `.env.local`.

### Port 8010 already in use

Windows sometimes keeps a dead listener. Use **8011**:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8011
# then in web terminal:
$env:VOXLOOM_API_PROXY_ORIGIN="http://127.0.0.1:8011"
```

Or run `scripts/dev-up.ps1`.

### Two APIs on 8010 and 8011

You may hit an **old** process missing newer routes (`/permissions`, `/alerts`). Stop the stale one or always proxy to the API you just started.

### Postgres connection refused

Compose must be up on **5433** (not 5432). Match `DATABASE_URL` in `.env`.

### MinIO pull failed

Expected in some environments (registry 401). Skip media for now; see [STATUS.md](./STATUS.md) external blockers.

### 422 on workspace-scoped routes

The client must send a real workspace id. Empty `X-Workspace-Id` headers are skipped by the web client — refresh and pick a workspace if the header is missing.

## What “working” does **not** mean

| You see… | Means… |
|----------|--------|
| Connect blocked | Correct until OAuth apps + secrets exist |
| Empty Overview charts | Correct without demo seed |
| CapabilityGate / unfinished routes | Feature not claimed live yet |

See [STATUS.md](./STATUS.md) and [INTEGRATIONS.md](./INTEGRATIONS.md).

## Next reading

1. [PRODUCT_SPEC.md](./PRODUCT_SPEC.md) — product intent  
2. [ARCHITECTURE.md](./ARCHITECTURE.md) — system design  
3. [STATUS.md](./STATUS.md) — current truth
