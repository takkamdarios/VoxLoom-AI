# VoxLoom AI — Documentation hub

Start here if you are new to the repo. Documents are written for **operators and developers**, not as sprint diaries.

## Read in this order

| # | Doc | Who it is for | Time |
|---|-----|---------------|------|
| 1 | [GETTING_STARTED.md](./GETTING_STARTED.md) | Anyone running the app locally | ~15 min |
| 2 | [PRODUCT_SPEC.md](./PRODUCT_SPEC.md) | What the product is (and is not) | ~10 min |
| 3 | [ARCHITECTURE.md](./ARCHITECTURE.md) | How the pieces fit together | ~10 min |
| 4 | [STATUS.md](./STATUS.md) | What is done, mock, or blocked **today** | ~5 min |
| 5 | [INTEGRATIONS.md](./INTEGRATIONS.md) | Connectors and honesty rules | ~5 min |
| 6 | [ROADMAP.md](./ROADMAP.md) | Phase plan and exit criteria | ~5 min |

Then open what you need:

| Topic | Doc |
|-------|-----|
| Security baselines | [SECURITY.md](./SECURITY.md) |
| Privacy / GDPR posture | [PRIVACY.md](./PRIVACY.md) |
| How we test | [TEST_PLAN.md](./TEST_PLAN.md) |
| Feature → code → test map | [TRACEABILITY.md](./TRACEABILITY.md) |
| Design decisions | [adr/](./adr/) |
| Repo landing page | [../README.md](../README.md) |

## Status words (memorize these)

Every doc and the UI use the same vocabulary:

| Status | Plain English |
|--------|----------------|
| `TESTED_MOCK` | Works locally with fixtures/mocks. **Not** live production traffic. |
| `IMPLEMENTED` | Code exists; may not have full automated proof yet. |
| `IN_PROGRESS` | Actively being built. |
| `NOT_IMPLEMENTED` / `NOT_STARTED` | Intentionally unfinished — UI should gate or stay empty. |
| `BLOCKED_EXTERNAL` | Waiting on credentials, partner access, or infra outside this repo. |
| `VERIFIED_SANDBOX` | Proven against a provider sandbox (not claimed yet). |
| `VERIFIED_LIVE` | Proven against real production APIs (not claimed yet). |
| `DEFERRED` | Consciously postponed. |

**Rule:** mock success is never reported as live success.

## QA evidence packs (optional)

These are sprint records for auditors and future agents. Prefer the hub docs above for day-to-day work.

| Pack | Contents |
|------|----------|
| [QA_PRODUCTION_SPRINT.md](./QA_PRODUCTION_SPRINT.md) | Production UI / permissions / alerts evidence |
| [QA_TEST_MATRIX.md](./QA_TEST_MATRIX.md) | 120-scenario results |
| [QA_FINDINGS.md](./QA_FINDINGS.md) | Defects found during QA |
| [QA_EVIDENCE.md](./QA_EVIDENCE.md) | Command outputs / smoke notes |
| [QA_CLEANUP.md](./QA_CLEANUP.md) | How disposable fixtures were purged |

Long Cursor prompt archives (`VoxLoom_AI_Cursor_*.md`) are **source prompts**, not operator manuals.

## Monorepo map (one glance)

```text
apps/web          → Next.js UI (port 3010)
services/api      → FastAPI (port 8010 or 8011)
services/worker   → Celery workers (jobs / media later)
packages/brand    → Signal Beacon SVG + tokens
infra/compose     → Postgres, Redis, MinIO
docs/             → You are here
scripts/          → Windows helpers (e.g. dev-up.ps1)
```

## Need help?

1. App will not start → [GETTING_STARTED.md](./GETTING_STARTED.md#troubleshooting)  
2. Is feature X real? → [STATUS.md](./STATUS.md) + [INTEGRATIONS.md](./INTEGRATIONS.md)  
3. Where is the code? → [TRACEABILITY.md](./TRACEABILITY.md)
