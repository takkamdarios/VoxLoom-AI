# VoxLoom AI — Implementation Status

**Last updated:** 2026-12-20  
**Current phase focus:** Phase 2 War Room persistence started  
**Overall:** IN_PROGRESS

Status legend: `NOT_STARTED` | `IN_PROGRESS` | `IMPLEMENTED` | `TESTED_MOCK` | `VERIFIED_SANDBOX` | `VERIFIED_LIVE` | `BLOCKED_EXTERNAL` | `DEFERRED`

## Session log

### 2026-12-20 — Phase 0 + Phase 1

- Fresh repository; kit contained master prompt + `brand/logo-concepts.png` only (no prior Social Inovasion starter).
- Selected brand: **Signal Beacon (option 05)** — SVG emblem + animations in `apps/web`.
- Scaffolded monorepo: Next.js web (`@voxloom/web`), FastAPI API, Celery stub, Compose, docs, CI.
- Postgres + Redis healthy via Docker Compose (ports 5433 / 6380).
- MinIO image pull **blocked** by registry auth in this environment → profile `media` deferred (Phase 4).
- Migrations applied; seed inserted **35 agents** + DEMO workspace.
- Live smoke + browser verification of login, overview DEMO math, agents roster.

## Phase 0 — Baseline

| Item | Status | Notes |
|------|--------|-------|
| Repo audit | IMPLEMENTED | Fresh repo |
| Spec docs + ADRs + TRACEABILITY | IMPLEMENTED | `docs/*` |
| Docker Compose (Postgres/Redis) | TESTED_MOCK | Healthy |
| MinIO | BLOCKED_EXTERNAL | Registry 401 / pull denied; optional profile `media` |
| FastAPI + health | TESTED_MOCK | `/health` ok |
| Alembic migration `0001` | TESTED_MOCK | Applied on Postgres |
| pytest harness | TESTED_MOCK | **10/10 passed** |
| CI workflow | IMPLEMENTED | `.github/workflows/ci.yml` |
| `.env.example` | IMPLEMENTED | Dummy values only |

## Phase 1 — Foundation / UI

| Item | Status | Notes |
|------|--------|-------|
| Signal Beacon SVG + tokens | TESTED_MOCK | `apps/web/public/brand/*` |
| Splash / beacon animations | IMPLEMENTED | Reduced-motion respected |
| Auth register/login/session | TESTED_MOCK | Cookie + `/api` rewrite |
| Multi-tenant workspaces + RBAC | TESTED_MOCK | Cross-tenant denied in pytest |
| Onboarding brand + vocab | IMPLEMENTED | API + `/brand` UI |
| Vocab forbidden-word checker | TESTED_MOCK | Unit tests (case/unicode) |
| App shell + all nav routes | TESTED_MOCK | Phase badges on future routes |
| Overview DEMO fixture | TESTED_MOCK | 64800 / 6.73% / 76.67% verified API+UI |
| 35 agent registry API + UI | TESTED_MOCK | Seed + `/agents` UI |
| Honest disconnected connectors | TESTED_MOCK | Shown as disconnected |

## Phase 2 — Orchestration / War Room (in progress)

| Item | Status | Notes |
|------|--------|-------|
| Conversations + messages tables | TESTED_MOCK | Migration `0002` |
| War Room API (CRUD + mentions) | TESTED_MOCK | Deterministic agent ack (not live LLM) |
| War Room UI (persisted chat) | IMPLEMENTED | `/war-room` |
| Atlas/Sentinel graph runtime | NOT_STARTED | |
| Lexis/Guardian/Judge pipeline | NOT_STARTED | |
| SSE reconnect stream | NOT_STARTED | Polling via reload for now |
| Approvals hash binding | NOT_STARTED | |

## Phase 3–6

| Phase | Status |
|-------|--------|
| 3 TikTok read + intelligence + inbox | NOT_STARTED |
| 4 Media / FFmpeg / providers | NOT_STARTED (MinIO blocked locally) |
| 5 Scheduler / notifications | NOT_STARTED |
| 6 Expansion / SIWC / Helm | NOT_STARTED |

## External blockers

| Blocker | Impact | Fallback |
|---------|--------|----------|
| MinIO image pull (registry 401) | No local object storage yet | Defer media until pull works or alternate image approved |
| TikTok / Meta / YouTube credentials | No live social | Disconnected + capability honesty |
| OpenAI / Runway keys | No live generation | Mock adapters (Phase 2+) |
| WhatsApp Business sender | No live WA | In-app/email later |
| Sign in with ChatGPT commercial | Optional mode unavailable | Local auth |

## Evidence (commands & outcomes)

```
# API unit/integration
cd services/api && .venv\Scripts\python.exe -m pytest -q
→ 11 passed (includes war-room persistence)

# Web
pnpm --filter @voxloom/web test      → 10 passed
pnpm --filter @voxloom/web typecheck → ok (after War Room page)

# Compose
docker compose -f infra/compose/docker-compose.yml up -d postgres redis
→ postgres healthy :5433, redis healthy :6380

# Migrate + seed
alembic upgrade head
python -m app.scripts.seed
→ New agents inserted: 35. DEMO login: demo@example.com / demo-password-change-me

# Live smoke
python scripts/smoke_api.py
→ login 200, agents 35, views 64800, eng 6.73, reply 76.67, SMOKE_OK

# Browser (localhost:3010)
→ Login → Overview DEMO metrics + disconnected connectors
→ Agents page: 35 agents grouped by department, idle status
```

## Verified readiness (Phase 0–1 acceptance slice)

| Criterion | Result |
|-----------|--------|
| App build / migrations / startup | PASS (local) |
| 35 unique agent definitions persisted | PASS |
| DEMO math 64800 / ~6.73% / ~76.67% | PASS |
| Cross-tenant denial | PASS (pytest) |
| Logo 05 Signal Beacon in UI | PASS (visual) |
| No fake live connections | PASS |
| Playwright e2e suite | NOT_STARTED |
| WCAG full audit | DEFERRED |

**Count (Phase 0–1 core):** ~18 verified / ~22 targeted (e2e/a11y/minio remaining).

## Next actions (Phase 2 continued)

1. Atlas/Sentinel orchestration graph with deterministic mock LLM + task DAG.
2. Lexis + Guardian + Judge review pipeline on drafts (strict gates, score ≥90).
3. SSE event stream with reconnect/dedup IDs (replace poll-on-send).
4. Approvals binding to artifact hash + immutable audit.
5. Agent builder safe tool scopes (cannot bypass Guardian/Judge).

## How to run (Windows)

```powershell
Copy-Item .env.example .env
docker compose -f infra/compose/docker-compose.yml up -d postgres redis
cd services/api
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed
uvicorn app.main:app --reload --port 8010

# other terminal
cd "D:\voxLoom AI"
pnpm install
pnpm --filter @voxloom/web dev
```

- Web: http://localhost:3010  
- API: http://localhost:8010/docs  
- DEMO: `demo@example.com` / `demo-password-change-me`
