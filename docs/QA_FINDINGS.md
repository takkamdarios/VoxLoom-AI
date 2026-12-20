# QA Findings — War Room / Connections sprint

> **Reader note:** Historical defect log from the War Room / Connections sprint. Most items below were **repaired in that sprint**. Current truth: [STATUS.md](./STATUS.md). Hub: [README.md](./README.md).

**Branch:** master (local working tree with i18n/theme changes)  
**Date:** 2026-12-20  
**Severity:** P0 critical · P1 high · P2 medium · P3 low

| ID | Sev | Evidence | Expected | Repair |
|----|-----|----------|----------|--------|
| WR-01 | P0 | `war_room.py` invents agent ack for any `@mention` without validating registry | Unknown/disabled mentions must fail clearly; only registered agents may respond | Validate against `agent_definitions`; reject unknown; create real tasks |
| WR-02 | P0 | `max(sequence)+1` without unique constraint / lock | Concurrent-safe per-room ordering | Sequence allocator table + unique `(conversation_id, sequence)` |
| WR-03 | P1 | UI always fetches `after_sequence=0`, no SSE | Pagination + incremental sync / SSE | Cursor pagination + SSE stream |
| WR-04 | P1 | Raw `task_event` JSON in transcript | Human-readable event cards; JSON in diagnostics only | Event card renderer |
| WR-05 | P1 | No room kinds (DM/team/project/archive), no pin/search | Full conversation rail | Expand conversation model + API |
| WR-06 | P1 | No mention autocomplete / multiline composer | Sticky composer with @autocomplete | Redesigned War Room UI |
| WR-07 | P0 | Connections treats any non-`disconnected` as connected | Distinct lifecycle states | Dedicated connections API + honest badges |
| WR-08 | P0 | Connect buttons disabled; no lifecycle | Connect/Test/Refresh/Disconnect | Mock adapters + persistent connection rows |
| WR-09 | P1 | `seed.py` mixes permanent agents with demo user/password/metrics | Separate bootstrap vs QA fixtures | Split scripts; purge demo from default startup |
| WR-10 | P2 | CI workflow omitted from remote (workflow OAuth scope) | CI present when token allows | Keep local workflow; document |
| WR-11 | P2 | No idempotency on message POST | Retry must not duplicate | `client_message_id` unique constraint |
| WR-12 | P1 | No workspace abort on room switch | Stale fetches must not overwrite | AbortController + request tokens in UI |

## Repair tracking

Findings above are addressed in this sprint unless marked DEFERRED / BLOCKED_EXTERNAL.
