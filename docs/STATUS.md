# VoxLoom AI — Implementation Status

**Last updated:** 2026-12-20  
**Current phase focus:** Production UI + permissions + alerts  
**Overall:** IN_PROGRESS (customer-facing phase chrome removed; permissions/alerts TESTED_MOCK; live OAuth BLOCKED_EXTERNAL)

### 2026-12-20 — Production UI / Connections / Permissions

- Removed PhaseBadge/PhasePage from customer UI; accordion nav + workspace tabs; unfinished routes use CapabilityGate.
- Permissions API + page (19 actions, no delete_*); alerts feed + header unread; editable profile/password.
- Connections: brand icons, measured health ping, actions menu, ConnectingBeacon.
- Dashboard: URL filters + collapsible panels; non-demo empty performance → Connect CTA.
- Migration `0005` applied locally. Evidence: `docs/QA_PRODUCTION_SPRINT.md`.
- Vitest **66 passed**; production API suites **42 passed**.

### 2026-12-20 — QA / War Room / Connections sprint

- Professional War Room UI (3-panel shell, rail, composer @autocomplete, event cards, SSE/poll).
- War Room backend: validated mentions, multi-agent acks, system rejections, sequence allocator, idempotent `client_message_id`, SSE `/events`, pin/archive, agent DM routing.
- Connections Center: dedicated API + mock lifecycle; distinct statuses; mock never counts as live.
- Seed split: `bootstrap_agents` / opt-in `--with-demo` / isolated `qa_seed` + `qa_purge` + `qa_verify_clean`.
- **API tests:** 149 passed, 73 skipped, 0 failed. **Web vitest:** 24 passed.
- **120-scenario matrix:** see `docs/QA_TEST_MATRIX.md` (PASS / SKIPPED / BLOCKED — 0 FAIL among IDs).
- Local Postgres cleaned: DEMO fixture removed; 35 agents retained; `qa_verify_clean` ok.
- Evidence: `docs/QA_FINDINGS.md`, `docs/QA_EVIDENCE.md`, `docs/QA_CLEANUP.md`.

### 2026-12-20 — EN/FR language switch + themes

- UI i18n dictionaries (`en` / `fr`) with `LocaleProvider` + header/settings switcher.
- Themes: Dark / White / Gold.
- `PATCH /auth/me/locale` persists account preference (`en`|`fr`).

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
| Honest disconnected connectors | TESTED_MOCK | Superseded by Connections Center lifecycle |

## Phase 2 — Orchestration / War Room

| Item | Status | Notes |
|------|--------|-------|
| Conversations + messages + sequences | TESTED_MOCK | Migrations `0002` + `0004` |
| War Room API (CRUD, mentions, tasks, SSE) | TESTED_MOCK | Deterministic mock acks; unknown/disabled rejected; idempotent retries |
| War Room UI (3-panel collaboration) | TESTED_MOCK | vitest helpers + API contract; Playwright widths SKIPPED |
| Connections Center lifecycle | TESTED_MOCK | Mock adapters; live → BLOCKED_EXTERNAL without credentials |
| Isolated QA seed/purge | TESTED_MOCK | Opt-in only; verified clean on local Postgres |
| Atlas/Sentinel graph runtime | NOT_STARTED | Ack-only mock today |
| Lexis/Guardian/Judge pipeline | NOT_STARTED | |
| Approvals hash binding | NOT_STARTED | |

## Phase 3–6

| Phase | Status |
|-------|--------|
| 3 TikTok read + intelligence + inbox | IN_PROGRESS (Connections mock + contract tests; live BLOCKED_EXTERNAL) |
| 4 Media / FFmpeg / providers | NOT_STARTED (MinIO blocked locally) |
| 5 Scheduler / notifications | NOT_STARTED (mock WhatsApp connect path only) |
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
# API (2026-12-20 QA sprint)
cd services/api; python -m pytest -q --tb=line
→ 149 passed, 73 skipped, 0 failed (~55s)

# Web
cd apps/web; pnpm exec vitest run
→ 24 passed (5 files)

# Compose
docker compose -f infra/compose/docker-compose.yml up -d postgres redis
→ postgres healthy :5433, redis healthy :6380

# Migrate + permanent bootstrap (no demo)
alembic upgrade head   # through 0004
python -m app.scripts.bootstrap_agents
→ 35 agents; no demo user

# Cleanup verification (Postgres)
python -m app.scripts.qa_verify_clean
→ ok: true, residual 0, agents 35/35
```

## Verified readiness

| Criterion | Result |
|-----------|--------|
| App migrations through `0004` | PASS (local Postgres) |
| 35 unique agent definitions persisted | PASS |
| War Room collaboration API + UI shell | PASS (TESTED_MOCK) |
| Connections lifecycle (mock) | PASS (TESTED_MOCK) |
| Cross-tenant denial | PASS (pytest) |
| No fake live connections / no default demo login | PASS |
| 120-scenario matrix executed | PASS (with honest SKIPPED/BLOCKED) |
| Disposable DEMO/QA data purged from local DB | PASS |
| Playwright e2e / full responsive matrix | SKIPPED (not installed) |
| Live social OAuth | BLOCKED_EXTERNAL |
| MinIO | BLOCKED_EXTERNAL |

## Next actions

1. Atlas/Sentinel orchestration graph with deterministic mock LLM + task DAG.
2. Lexis + Guardian + Judge review pipeline on drafts (strict gates, score ≥90).
3. Playwright install for B09/B10 browser widths and full creator walkthrough.
4. Approvals binding to artifact hash + immutable audit.
5. Live provider adapters only after credentials are configured securely (never paste secrets into chat).

## How to run (Windows)

```powershell
Copy-Item .env.example .env
docker compose -f infra/compose/docker-compose.yml up -d postgres redis
cd services/api
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.bootstrap_agents
uvicorn app.main:app --reload --port 8010

# other terminal
cd "D:\voxLoom AI"
pnpm install
pnpm --filter @voxloom/web dev
```

- Web: http://localhost:3010  
- API: http://localhost:8010/docs  
- Create an account via Register (no seeded demo password)
