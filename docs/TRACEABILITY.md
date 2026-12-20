# Traceability matrix

Use this page to answer: **“Where is feature X, and how do we prove it?”**

| Column | Meaning |
|--------|---------|
| Feature | Operator-facing capability |
| Endpoint / Screen | API route and/or UI path |
| Test | Primary automated proof |
| Phase | Roadmap phase (or Prod sprint) |
| Status | Shared vocabulary — see [docs hub](./README.md#status-words-memorize-these) |

Full 120-ID QA outcomes: [QA_TEST_MATRIX.md](./QA_TEST_MATRIX.md).

## Matrix

| Feature | Endpoint / Screen | Test | Phase | Status |
|---------|-------------------|------|-------|--------|
| Health | `GET /health` | `test_health` | 0 | `TESTED_MOCK` |
| Auth register/login | `/auth/*`, `/login` | `test_A02_*`, `test_auth_*` | 1 | `TESTED_MOCK` |
| Workspaces / tenancy | `/workspaces`, header scope | `test_A06_*`–`A08_*`, `test_tenancy` | 1 | `TESTED_MOCK` |
| Brand profile | `/brand`, `/brand` UI | `test_brand_*` / matrix E | 1 | `TESTED_MOCK` |
| Vocabulary rules | `/brand/vocabulary` | `test_vocab_*`, `test_E01_*` | 1 | `TESTED_MOCK` |
| Agent registry (35) | `/agents`, `/agents` UI | `test_agents_*`, `test_D10_*` | 1 | `TESTED_MOCK` |
| DEMO dashboard math | `/metrics/demo` (demo only) | `test_demo_metrics`, `test_I01_*` | 1 | `TESTED_MOCK` (opt-in) |
| Signal Beacon brand | `public/brand/*` | visual / unit | 1 | `TESTED_MOCK` |
| App shell + i18n/themes | nav, locale, theme | vitest + locale API | 1 | `TESTED_MOCK` |
| War Room collaboration API | `/war-room/*` | `test_war_room_*`, `test_C01_*`–`C10_*` | 2 | `TESTED_MOCK` |
| War Room UI shell | `/war-room` | `war-room.test.tsx`, B01–B08 | 2 | `TESTED_MOCK` |
| War Room SSE | `/war-room/.../events` | `test_C08_*`, `test_sse_*` | 2 | `TESTED_MOCK` |
| Connections lifecycle | `/connections/*`, `/connections` | `test_connections_*`, G/H matrix | 3 | `TESTED_MOCK` |
| Connection health ping | `/connections/{id}/test` | `test_connection_health_*` | Prod | `TESTED_MOCK` |
| Permissions (no delete) | `/permissions`, `/permissions` UI | `test_permissions_*` | Prod | `TESTED_MOCK` |
| Alerts center | `/alerts*`, header bell | `test_alerts_*` | Prod | `TESTED_MOCK` |
| User profile / password | `/auth/me/profile`, `/settings/profile` | `test_profile_*` | Prod | `TESTED_MOCK` |
| Production nav / tabs / gates | Sidebar, WorkspaceTabs, CapabilityGate | vitest nav/tabs | Prod | `TESTED_MOCK` |
| QA seed / purge / verify | `app.scripts.qa_*` | `test_L06_*`–`L10_*` | QA | `TESTED_MOCK` |
| Atlas/Sentinel graph | — | D01–D03 SKIPPED | 2 | `NOT_STARTED` |
| Judge pipeline | review APIs | E07–E10 SKIPPED | 2 | `NOT_STARTED` |
| Live TikTok/Meta/YouTube | OAuth | H01–H06 BLOCKED | 3 | `BLOCKED_EXTERNAL` |
| FFmpeg render | media worker | J01–J10 SKIPPED | 4 | `NOT_STARTED` |
| Scheduler / outbox | jobs | K01–K06 SKIPPED | 5 | `NOT_STARTED` |
| Meta/YouTube/SIWC live | connectors | — | 6 | `BLOCKED_EXTERNAL` |

## How to extend this table

When you ship a feature:

1. Add a row **before** merging.  
2. Point at a real test file or mark `SKIPPED` / `BLOCKED` honestly.  
3. Update [STATUS.md](./STATUS.md) in the same PR.  
4. Never upgrade status to `VERIFIED_LIVE` without sandbox/live evidence.  
