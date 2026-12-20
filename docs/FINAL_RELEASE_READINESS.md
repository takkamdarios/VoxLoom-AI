# Final release readiness report

**Date:** 2026-12-20  
**Commit (at report generation):** `f8eb658` + remediation slice (local working tree)  
**Prompt:** `docs/VoxLoom_AI_Cursor_Complete_Remediation_and_Release_Prompt.md`

## Executive summary

This remediation slice closed the highest-impact **AUD-01…AUD-10 / AUD-14** release blockers that were still open on the audited tree, added mandatory **PasswordField** reveal UX, replaced several CapabilityGate-only pages with honest empty workflow shells, wired overview filters into the API, and proved In-app live Connect end-to-end.

**Full production release is not claimed.** TikTok Login Kit OAuth and OpenAI live Connect are implemented (need real credentials to verify end-to-end). Meta/YouTube adapters, Atlas/Judge graph execution, FFmpeg Studio, durable scheduler, and Playwright CI remain open or externally blocked. See gates below.

## Implemented in this slice

| Area | Evidence |
|------|----------|
| AUD-01 QA mock hooks gated | `services/qa_guards.py`; production rejects `mode=mock` / `simulate` / `qa_run_id` |
| AUD-02 / AUD-08 execution policy | `services/execution_policy.py`; Guardian/analyst/mock/missing account denied for publish |
| AUD-04 DM one agent | War Room create rejects empty/multi DM participants |
| AUD-05 archive read-only | Posting to archived rooms → `409 ROOM_ARCHIVED` |
| AUD-06 overview filters | `GET /overview?range=&platform=&compare=` filters tasks + connection summary |
| AUD-07 analyst RBAC | War Room mutations require editor+ |
| AUD-09 Unicode vocab offsets | `services/vocab.py` exact NFKC/casefold map; `ß test` → `test` at 2:6 |
| AUD-10 connection UI keys | Connections page keys notices/overrides/health by account id |
| AUD-14 whitespace | Empty/whitespace messages → 422 |
| Password reveal | `PasswordField` on login, register, profile password/email |
| Workflow shells | `/inbox`, `/approvals`, `/analytics`, `/calendar`, `/studio` honest empty states |
| In-app live Connect | Existing `live_in_app.py` + round-trip tests |
| AUD regressions | `tests/test_aud_regressions.py` |

## Audit ledger (AUD-01…AUD-18)

| ID | Status after slice | Notes |
|----|--------------------|-------|
| AUD-01 | **FIXED** (local) | Production/staging reject mock hooks; test/dev allow |
| AUD-02 | **FIXED** (local) | Guardian denied publish via policy service |
| AUD-03 | **PARTIAL** | Only `in_app` live adapter; social still 501/503 |
| AUD-04 | **FIXED** | Exactly one DM agent |
| AUD-05 | **FIXED** | Archive mutations blocked |
| AUD-06 | **PARTIAL** | Server accepts filters; demo baseline still fixed; no export/charts DB yet |
| AUD-07 | **FIXED** | Analyst cannot create rooms |
| AUD-08 | **FIXED** | Mock/missing account + external writes gate on publish |
| AUD-09 | **FIXED** | Unicode offset map |
| AUD-10 | **FIXED** (UI) | Account-id keyed state |
| AUD-11 | **PARTIAL** | Client allowlist only; no server canonical URL field |
| AUD-12 | **PARTIAL** | Permissions CAS exists; brand still bump-without-expected |
| AUD-13 | **PARTIAL** | Sequence/idempotency present; SSE still short-lived |
| AUD-14 | **PARTIAL** | Whitespace fixed; read cursors still hardcoded 0 |
| AUD-15 | **OPEN** | QA verifier still narrow; partner mutation risk |
| AUD-16 | **PARTIAL** | Alerts exist; no unique fingerprint constraint |
| AUD-17 | **PARTIAL** | 5 workflows shelled; 9 gates remain; no dirty-tab guard |
| AUD-18 | **OPEN** | CI SQLite; no Playwright/Postgres CI green proof this run |

## Test results (commands after fixes)

```text
# Targeted AUD + permissions + connections
cd services/api
python -m pytest tests/test_aud_regressions.py tests/test_vocab.py tests/test_permissions.py tests/test_connections.py -q
→ 40 passed

# Full API suite (final after F10 + UI-contract fixes)
python -m pytest -q
→ 189 passed, 73 skipped, 0 failed (~78s)

# Web
cd apps/web
pnpm exec vitest run
→ 66 passed (12 files)
```

### Browser smoke (manual / agent)

- Login `owner@example.com` → Overview shows **In-app = Verified (write)** after live Connect  
- Connections → TikTok Connect → honest FR/EN block listing missing `TIKTOK_*` credentials; with keys → OAuth redirect  
- Connections → OpenAI Connect → verifies `OPENAI_API_KEY` when set  
 
- No mock Connect button in product UI  

## Isolated QA seed / cleanup

Scripts remain: `pnpm qa:seed`, `pnpm qa:purge`, `pnpm qa:verify-clean` with `--confirm-test-environment`.  
This remediation run used API TestClient fixtures (in-memory SQLite) for AUD regressions; disposable Postgres QA seed was not required to prove the AUD unit/API gates. When using Postgres QA:

```powershell
pnpm qa:seed -- --run-id rem_2026_12_20 --confirm-test-environment
# …tests…
pnpm qa:purge -- --run-id rem_2026_12_20 --confirm-test-environment
pnpm qa:verify-clean
```

Preserve: 35 agents, migrations, owner accounts, non-QA workspaces.

## Remaining CapabilityGate routes (honest, not fake-live)

`/agents/builder`, `/automations`, `/audit`, `/intelligence/*`, `/privacy`, `/quality`, `/strategy` — still gated until real workflows ship.

## External blockers (exact user actions)

| Blocker | User action required |
|---------|----------------------|
| TikTok / Meta / YouTube / Google OAuth apps | Create developer apps; put secrets in local `.env` only |
| SMTP for email change | Configure `SMTP_*` |
| OpenAI / Runway paid keys | Supply keys + budget; still need live adapters |
| MinIO / FFmpeg | Fix registry pull; install FFmpeg path |
| GitHub Actions workflow scope | Token with `workflow` permission for CI push |
| Playwright | Install browsers; add e2e job |

## Release grades

| Gate | Result |
|------|--------|
| Local essential screens with honest behavior | **PARTIAL PASS** — core + shelled empties; not all 24 fully backend-backed |
| Password reveal on sensitive forms | **PASS** |
| 35 agents distinct graph execution | **FAIL** — registry + mock acks only |
| Postgres migrate + worker + media | **PARTIAL** — migrate ok locally; worker/media incomplete |
| Full unit/API/browser/CI green | **PARTIAL** — API/vitest strong; Playwright/CI incomplete |
| QA fixtures purged | **N/A this run** (TestClient) / scripts ready |
| Live production | **NOT CLAIMED** |

## Next sequential slices (prompt §12)

1. Brand CAS + read cursors + alert unique constraints (AUD-11/12/14/16)  
2. Atlas/Sentinel/Judge deterministic graph + agent contract suite  
3. ~~First social read adapter (TikTok) behind real OAuth when credentials exist~~ (code complete; sandbox proof still needed)  
 
4. Studio FFmpeg worker + calendar outbox  
5. Playwright matrix + Postgres CI  

---

*Internal engineering labels only. No subjective “100% ready” claim.*
