# Final release readiness report

**Date:** 2026-12-20  
**Base audit commit:** `d72b667ab82f23baa2988fdb89fadfe0de7d508a`  
**Working tree:** remediation in progress (uncommitted unless noted)  
**API contract version:** `2026-12-20`  
**App version:** `0.2.0`

## Executive summary

This slice remediates infrastructure reliability, removes influencer developer-credential UX, introduces operator-level social OAuth + authorization attempts, renames War Room → **LoomCircle** with a real agent runtime path, adds overview custom/compare metrics, WhatsApp phone preferences, Ayrshare stubs, health/ready versioning, and worker task modules.

**Full production release is not claimed.** Live social Connect still requires operator developer apps and provider approvals. Durable scheduler execution, Facebook Page picker UI, full analytics sync, comprehensive seeded QA (10 users / 500 messages), and Playwright CI remain open or external.

## Defects identified (vs `d72b667`)

| Defect | Root cause | Correction |
|--------|------------|------------|
| Stale multi-port API / wrong proxy | Ghost listeners on 8010–8012; web pointed at wrong origin | `scripts/dev-down.ps1`, hardened `dev-up.ps1`, `PUBLIC_API_URL` aligned, ApiCompatGate |
| “Not a member of this workspace” | Cookie session vs React/localStorage workspace desync | Clear membership on 403; hard nav after login; pass `workspaceId` on credential saves |
| Influencer Client ID/Secret forms | Workspace vault treated as platform app store | Operator env-only for social; Networks page diagnostic-only |
| Stuck `connecting` after cancel | Provisional connection without attempt lifecycle | Migration `0008` `oauth_authorization_attempts`; atomic consume; cancel/fail cleanup |
| TikTok PKCE assumed for web | Desktop/mobile PKCE copied onto Login Kit Web | Web flow uses CSRF `state` only (official guide 2026-12-20) |
| War Room mock-only product | Deterministic acks as default | `agent_runtime.py` live OpenAI path; honest AI_NOT_CONFIGURED when no key |
| Military naming | War Room / Salle de guerre in UI | LoomCircle EN/FR; `/loomcircle` canonical; `/war-room` redirect + API alias |
| Overview custom/compare no-ops | Filters accepted but ignored | Real bounds + `prior_open_tasks` / period fields |
| WhatsApp BYOK for influencers | User asked for Business tokens | Operator sender env; user phone + consent via `/notifications/preferences` |
| No readiness / contract version | `/health` only | `/health` version fields + `/ready` Postgres/Redis; web contract gate |
| Worker README-only | No `app.tasks` | Celery tasks stubs for agent + scheduled actions |

## Files changed (high level)

- **Infra:** `main.py`, `config.py`, `schemas.py`, `scripts/dev-up.ps1`, `scripts/dev-down.ps1`, `ApiCompatGate`, `api-contract.ts`
- **Social:** `connections.py`, `oauth.py`, `oauth_flow.py`, `live_tiktok.py`, `provider_creds.py`, `live_ayrshare.py`, `0008_*.py`, Connections + Networks UI, `docs/SOCIAL_INTEGRATIONS.md`
- **LoomCircle:** `war_room.py` router dual-mount, `agent_runtime.py`, `/loomcircle` page, i18n, nav, API client
- **Metrics / notifications:** `metrics.py`, `0009_*.py`, `notifications.py`, OverviewDashboard filters
- **Worker:** `app/worker.py`, `app/tasks/*`
- **Tests:** oauth attempts, agent runtime, overview filters, notification prefs, matrix/contract updates

## Test counts (this run)

| Suite | Result |
|-------|--------|
| API full `pytest -q` | **258 passed**, 72 skipped, 0 failed (~108s) |
| Web `vitest run` | **76 passed** (14 files) |
| Migrations | Head `0009` applied on local Postgres |

Do not treat skipped `BLOCKED_EXTERNAL` / `NOT_IMPLEMENTED` matrix rows as green live proof.

## Live integration verification

| Integration | Status |
|-------------|--------|
| In-app notifications Connect | Verified previously (live) |
| TikTok / Instagram / Facebook / YouTube | Code path ready; **blocked** until operator apps + HTTPS callbacks + provider approvals |
| Ayrshare | Central social path (Link Sessions); live linking needs `AYRSHARE_API_KEY` |
| OpenAI LoomCircle replies | Runs when `OPENAI_API_KEY` or workspace BYOK present |
| WhatsApp send | Gated; preferences API only in this slice |

## External prerequisites (operator)

1. Register TikTok Login Kit Web app; HTTPS redirect; set `TIKTOK_CLIENT_KEY` / `SECRET`.
2. Instagram Login app + dedicated `INSTAGRAM_*` + redirect (do not reuse Facebook callback).
3. Facebook Login + Page permissions; dedicated `META_*` redirect; implement Page picker before auto-connect.
4. Google OAuth web client + YouTube Data/Analytics APIs; test users; `GOOGLE_*` / `YOUTUBE_*`.
5. Optional Ayrshare Business plan — do not enable without authorization.
6. WhatsApp Business Cloud API sender env for delivery; influencers only add phone + consent.

Exact docs: `docs/SOCIAL_INTEGRATIONS.md`.

## Seeded-data cleanup

Not executed in this slice (no full 10-user / 500-message seed run). Existing scripts remain:

```powershell
pnpm qa:seed -- --run-id rem_YYYY_MM_DD --confirm-test-environment
pnpm qa:purge -- --run-id rem_YYYY_MM_DD --confirm-test-environment
pnpm qa:verify-clean
```

Preserve 35 agents, migrations, owner accounts, non-QA workspaces.

## Exact startup commands (Windows)

```powershell
# Infra
pnpm compose:up
cd services/api
.\.venv\Scripts\python.exe -m alembic upgrade head

# Clean ports + start API+web (preferred)
cd ../..
powershell -File scripts\dev-down.ps1
powershell -File scripts\dev-up.ps1

# Health
curl http://127.0.0.1:8010/health
curl http://127.0.0.1:8010/ready
# Web: http://localhost:3010
# Login: owner@example.com / owner-change-me
```

Optional worker (requires Redis):

```powershell
cd services/api
.\.venv\Scripts\celery.exe -A app.worker.celery_app worker -Q ai,delivery,media -l info
```

## Remaining open (honest)

- Facebook multi-Page selection UI + pagination UX
- Provider-specific analytics sync DB model (followers/views/reach) — overview still uses task counts + connection summary, not invented zeros
- Full LoomCircle supervisor graph (revision cycles, GDPR/Judge gates end-to-end)
- Durable job store + scheduler recovery proofs
- Password recovery, full GDPR export/delete workflows
- Playwright E2E + Postgres CI green proof
- Comprehensive seed (3 workspaces, 10 users, 15 rooms, 500 messages) + purge evidence
- Live sandbox proof per network (30 scenarios) once credentials exist

## Definition of Done status

| Criterion | Status |
|-----------|--------|
| Frontend ↔ correct API | Improved (compat gate + dev-up) |
| Migrations applied | `0008`, `0009` on local Postgres |
| No influencer Client Secret forms for social | **Done** |
| No military UI naming | **Done** (LoomCircle) |
| Real LoomCircle AI path | **Done** when key present; honest unavailable otherwise |
| No false Connected | Preserved / strengthened via attempts |
| Live social verified | **Not claimed** |
| Seed cleanup evidence | **Not yet** |
| Full green matrix + Playwright | **Not yet** |
