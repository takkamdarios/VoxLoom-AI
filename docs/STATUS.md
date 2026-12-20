# Implementation status

**Last updated:** 2026-12-20  
**Overall:** `IN_PROGRESS`  
**Focus:** Complete remediation slice (AUD regressions + PasswordField + workflow shells)  

> For “how do I run this?” see [GETTING_STARTED.md](./GETTING_STARTED.md).  
> Release evidence: [FINAL_RELEASE_READINESS.md](./FINAL_RELEASE_READINESS.md).  
> This page answers: **what works today, what is mock, and what is blocked.**

## At a glance

| Area | Status | One-line truth |
|------|--------|----------------|
| Auth + workspaces | `TESTED_MOCK` | Cookie sessions; multi-tenant isolation tested |
| Signal Beacon UI + themes + EN/FR | `TESTED_MOCK` | Dark / White / Gold; locale persisted |
| 35 agents registry | `TESTED_MOCK` | Seeded and listed in UI |
| War Room | `TESTED_MOCK` | Real collab shell + sequences/SSE; agent replies are mock acks |
| Connections Center | Live adapters for full catalog | Connect when credentials set; ChatGPT partner-gated |
| Permissions (19 actions) | `TESTED_MOCK` | No `delete_*`; UI + API gates |
| Alerts + profile | `TESTED_MOCK` | Unread feed; editable profile/password |
| Overview dashboard | `TESTED_MOCK` | Empty by default; Connect CTA; opt-in demo only |
| Atlas / Judge pipelines | `NOT_IMPLEMENTED` | Not wired |
| Live social OAuth | TikTok / Meta / YouTube implemented | Needs developer apps + redirect URIs |
| Media / FFmpeg / MinIO | `BLOCKED_EXTERNAL` / `NOT_STARTED` | Local object storage often blocked |
| Scheduler / outbox | `NOT_IMPLEMENTED` | No durable job runner yet |

### Status legend

| Code | Meaning |
|------|---------|
| `TESTED_MOCK` | Verified locally with mocks/fixtures |
| `IMPLEMENTED` | Present in code |
| `IN_PROGRESS` | Actively changing |
| `NOT_IMPLEMENTED` / `NOT_STARTED` | Not built |
| `BLOCKED_EXTERNAL` | Waiting on outside credentials/infra |
| `VERIFIED_SANDBOX` / `VERIFIED_LIVE` | Not claimed yet |
| `DEFERRED` | Postponed on purpose |

---

## What you can trust in a demo

**Safe to show**

- Login / register  
- Overview (honest empty or opt-in demo)  
- Agents (35)  
- War Room messaging UX (mock agent acknowledgements)  
- Connections catalog, Connect, health ping (live path)  
- Permissions matrix  
- Alerts + profile + language/theme  

**Do not claim as live**

- Real TikTok / Meta / YouTube / LinkedIn posting or analytics  
- Paid LLM generation  
- Email verification for address change  
- FFmpeg renders / MinIO media library  
- Atlas orchestration graph / Judge score gates  

---

## External blockers

| Blocker | Impact | What we do instead |
|---------|--------|--------------------|
| Social OAuth apps + secrets | All live adapters registered | Without keys → `BLOCKED_EXTERNAL`; with keys → OAuth redirect or credential verify |
| SMTP / mailer | Email change stuck | `501` honest response |
| MinIO registry pull | No local object storage | Defer media; initials avatar fallback |
| OpenAI / Runway keys | No live generation | Mock adapters |
| WhatsApp Business sender | No live WA | In-app alerts path |
| Sign in with ChatGPT | Optional mode off | Local auth only |

---

## Phase scoreboard

### Phase 0 — Baseline

| Item | Status |
|------|--------|
| Spec docs + ADRs + traceability | `IMPLEMENTED` |
| Docker Compose (Postgres/Redis) | `TESTED_MOCK` |
| MinIO | `BLOCKED_EXTERNAL` |
| FastAPI `/health` + Alembic | `TESTED_MOCK` |
| pytest + CI workflow | `TESTED_MOCK` / `IMPLEMENTED` |

### Phase 1 — Foundation / UI

| Item | Status |
|------|--------|
| Auth, tenancy, brand, vocab | `TESTED_MOCK` |
| Signal Beacon + splash | `TESTED_MOCK` |
| Overview + 35 agents | `TESTED_MOCK` |
| Customer phase badges removed | `IMPLEMENTED` (CapabilityGate instead) |

### Phase 2 — War Room / orchestration

| Item | Status |
|------|--------|
| Conversations, sequences, mentions, SSE | `TESTED_MOCK` |
| War Room 3-panel UI | `TESTED_MOCK` |
| Atlas / Sentinel graph | `NOT_STARTED` |
| Lexis / Guardian / Judge | `NOT_STARTED` |
| Approvals hash binding | `NOT_STARTED` |

### Phase 3–6 (summary)

| Phase | Status |
|-------|--------|
| 3 TikTok read + intelligence + inbox | `IN_PROGRESS` (live Connect catalog complete; owned-data sync still thin) |
| 4 Media / FFmpeg / providers | `NOT_STARTED` |
| 5 Scheduler / notifications | `NOT_STARTED` (in-app alerts exist) |
| 6 Expansion / SIWC / Helm | `NOT_STARTED` |

---

## How we verified (latest)

Evidence packs: [QA_PRODUCTION_SPRINT.md](./QA_PRODUCTION_SPRINT.md), [QA_TEST_MATRIX.md](./QA_TEST_MATRIX.md).

```text
API production suites (profile/permissions/alerts/connections)
→ 42 passed

Web vitest
→ 66 passed

Broader API suite (War Room QA day)
→ 149 passed, 73 skipped, 0 failed

Migrations
→ through 0005 on local Postgres

qa_verify_clean
→ residual 0; 35/35 agents
```

### Readiness checklist

| Criterion | Result |
|-----------|--------|
| Migrations through `0005` | PASS (local) |
| 35 agents persisted | PASS |
| War Room + Connections catalog | PASS (`TESTED_MOCK` UI / live blocked) |
| Cross-tenant denial | PASS (pytest) |
| No default fake live connections | PASS |
| Playwright full responsive matrix | SKIPPED |
| Live social OAuth | TikTok + Meta + YouTube adapters ready (need apps) |

---

## Next engineering priorities

1. Atlas/Sentinel orchestration graph (deterministic mock LLM + task DAG).  
2. Lexis + Guardian + Judge review pipeline (strict gates).  
3. Playwright install for responsive / creator walkthroughs.  
4. Approvals bound to artifact hash + immutable audit.  
5. Live provider adapters **only** after secrets are configured outside chat.

---

## Session history (compressed)

<details>
<summary>2026-12-20 — Production UI / Permissions</summary>

- Accordion nav + workspace tabs; CapabilityGate on unfinished routes.  
- Permissions API/UI (19 actions, no delete_*).  
- Alerts + profile/password.  
- Connections brand icons, health ping, ConnectingBeacon.  
- Dashboard filters + collapsible panels.  
- Migration `0005`. Vitest 66; production API suites 42.

</details>

<details>
<summary>2026-12-20 — War Room / Connections QA</summary>

- War Room 3-panel UI + backend sequences/SSE/idempotency.  
- Connections Center catalog (product UI no longer offers mock Connect).  
- Isolated `qa_seed` / `qa_purge` / `qa_verify_clean`.  
- 120-scenario matrix: PASS / SKIPPED / BLOCKED — 0 FAIL.  
- DEMO fixture purged; 35 agents retained.

</details>

<details>
<summary>2026-12-20 — i18n + themes</summary>

- EN/FR dictionaries; `PATCH /auth/me/locale`.  
- Themes: Dark / White / Gold.

</details>

<details>
<summary>2026-12-20 — Phase 0 + 1 bootstrap</summary>

- Fresh monorepo; Signal Beacon brand.  
- Compose Postgres/Redis; MinIO pull blocked.  
- Seed + smoke for auth/overview/agents.

</details>
