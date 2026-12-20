# QA evidence — War Room / Connections sprint

> **Reader note:** Raw command log from the QA sprint. Prefer [TEST_PLAN.md](./TEST_PLAN.md) for “how do I run tests?” Hub: [README.md](./README.md).

**Date:** 2026-12-20  
**Branch:** `master` + local working tree  
**Python:** 3.11 · **pytest:** 8.x · **vitest:** 5.1.2  

No secrets, tokens, or real social credentials appear in this file.

## Commands actually run

| # | Command | Outcome |
|---|---------|---------|
| 1 | `python -m pytest -q --tb=line` (`services/api`) | **149 passed, 73 skipped, 0 failed** in ~55s |
| 2 | `pnpm exec vitest run` (`apps/web`) | **24 passed** (5 files) |
| 3 | `alembic upgrade head` → Postgres `:5433/voxloom` | Applied `0003` (connections) + `0004` (war room collaboration) |
| 4 | Inspect + remove known DEMO fixture (`slug=demo`, `demo@example.com`, sole member) | Workspaces 0 · users 0 · conversations 0 · messages 0 |
| 5 | `python -m app.scripts.bootstrap_agents` | 35 agents present, 0 inserted |
| 6 | `python -m app.scripts.qa_verify_clean` (Postgres) | `ok: true`, residual all 0, agents 35/35 |

## Defects found and fixed this sprint

| ID | Defect | Fix |
|----|--------|-----|
| WR-email | `jo@radar.com` parsed as `@radar` mention | Lookbehind + email-domain rejection in `extract_mentions` |
| WR-idem | Idempotent retry returned later batches' followups | Stop at next human message |
| QA-path | Manifest dir resolved to `services/docs/...` | `parents[4]` → repo `docs/qa_manifests` |
| QA-partner | Purge of run A re-enabled `partner` while run B active | Restore `__disabled__` only when no QA conversations remain |
| Conn-badge | Non-`disconnected` treated as connected | Distinct lifecycle statuses + Connections API |
| Seed-mix | Permanent seed created demo user/password/metrics | Split `bootstrap_agents` / opt-in `--with-demo` / `qa_seed` |

## 120-scenario matrix summary

See `docs/QA_TEST_MATRIX.md`. Headline after fixes: scenario IDs remain **PASS / SKIPPED / BLOCKED** with **0 FAIL** among the 120 IDs. Skips are honest `NOT_IMPLEMENTED` or missing Playwright; blocked items need live credentials (TikTok/Instagram/Facebook/YouTube/WhatsApp/OAuth).

## Capability honesty

| Area | Status |
|------|--------|
| War Room UI (3-panel) | TESTED_MOCK (vitest + API) — browser widths not Playwright-run |
| War Room API (mentions, idempotency, SSE, pagination, isolation) | TESTED_MOCK |
| Connections lifecycle (mock) | TESTED_MOCK — never reported as live `verified_write` |
| Live OAuth / social writes | BLOCKED_EXTERNAL |
| Atlas graph / Judge gate / scheduler / FFmpeg pipeline | NOT_IMPLEMENTED (safe fallbacks asserted where applicable) |
| MinIO | BLOCKED_EXTERNAL (registry) |

## Cleanup proof (local Postgres)

After DEMO removal + bootstrap + verify-clean:

```json
{
  "ok": true,
  "residual": {"messages": 0, "conversations": 0, "tasks": 0, "connections": 0},
  "agents_present": 35,
  "agents_expected": 35,
  "problems": []
}
```

`DEMO_WORKSPACE_ENABLED` default and `.env` / `.env.example` set to `false`. Normal seed no longer prints a demo password.
