# Roadmap

Phases are **sequential acceptance gates**. A later phase does not start in production claims until prior evidence lands in [STATUS.md](./STATUS.md).

## Phase table

| Phase | Focus | Exit criteria (plain English) | Current |
|-------|--------|-------------------------------|---------|
| **0** | Baseline | Stack boots; tests run; docs exist | Done (`TESTED_MOCK` / `IMPLEMENTED`) |
| **1** | Foundation | Auth, tenancy, brand UI, 35 agents, honest dashboard | Done locally (`TESTED_MOCK`) |
| **2** | War Room + review | Collaboration shell + orchestration graph + Judge gates | **Partial** — shell/SSE mock; Atlas/Judge not started |
| **3** | TikTok read + intel + inbox | Fixture or sandbox verification; capability honesty | **Partial** — Connections catalog; live OAuth blocked |
| **4** | Media | Local playable renders; budget gates; provider adapters | Not started (MinIO often blocked) |
| **5** | Scheduler + delivery | Idempotent jobs; DST-safe; pause/cancel; notifications | Not started (in-app alerts exist) |
| **6** | Expansion | Meta/YouTube/LinkedIn, SIWC/MCP, hardening | Not started |

## Where we are (2026-12-20)

```text
[██████████] Phase 0
[██████████] Phase 1
[████░░░░░░] Phase 2   ← War Room UX/API done; graph/Judge still dark
[██░░░░░░░░] Phase 3   ← Connections catalog; live OAuth blocked
[░░░░░░░░░░] Phase 4–6
```

Plus a **production UI sprint** (permissions, alerts, profile, nav) that sits across phases — evidence in [QA_PRODUCTION_SPRINT.md](./QA_PRODUCTION_SPRINT.md).

## Near-term plan (engineering order)

1. **Atlas / Sentinel** deterministic mock orchestration (task DAG).  
2. **Lexis → Guardian → Judge** draft review with score gates.  
3. **Playwright** matrix for responsive + creator walkthrough.  
4. **Approvals** bound to artifact hash + audit log.  
5. **Live adapters** only after OAuth apps and secrets exist outside the chat.

## What “done” means for a phase

A phase is accepted when:

- Status codes in [STATUS.md](./STATUS.md) match reality  
- Traceability rows exist in [TRACEABILITY.md](./TRACEABILITY.md)  
- Automated tests cover the happy path + tenant denial  
- UI copy does not claim live success without real credentials  

## Out of scope (for now)

- Claiming `VERIFIED_LIVE` without sandbox/live evidence  
- Shipping delete-post / destructive social actions  
- Collecting social passwords in the product UI  
