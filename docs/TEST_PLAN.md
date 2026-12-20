# Test plan

Goal: prove **tenant safety**, **honest connectors**, and **core UX contracts** without claiming live provider success.

## Layers

| Layer | Tooling | What it covers |
|-------|---------|----------------|
| 1. API | `pytest` in `services/api` | Auth, tenancy, War Room, Connections, permissions, alerts |
| 2. Web unit | Vitest + Testing Library | Components, helpers, nav/gates |
| 3. E2E | Playwright (planned) | Full browser widths / creator walkthrough — **not installed yet** |
| 4. Provider contracts | Mock fixtures | Adapter status machines (Phase 3+) |
| 5. Security | pytest + CI | Cross-tenant denial, auth denial, secret scan |

## Commands (Windows)

```powershell
# --- API ---
cd services/api
.\.venv\Scripts\Activate.ps1
python -m pytest -q

# Focused production suites
python -m pytest tests/test_profile.py tests/test_permissions.py tests/test_alerts.py tests/test_connection_health.py tests/test_connections.py -q

# --- Web ---
cd ..\..\apps\web
pnpm exec vitest run
pnpm lint
pnpm typecheck
```

From repo root you can also use package scripts:

```powershell
pnpm --filter @voxloom/web test
pnpm --filter @voxloom/web lint
pnpm --filter @voxloom/web typecheck
```

## Acceptance checklist (local)

Use this after a fresh setup ([GETTING_STARTED.md](./GETTING_STARTED.md)):

- [ ] `alembic upgrade head` applies through latest migration (`0005+`)  
- [ ] Seed/bootstrap yields **35** unique agents  
- [ ] Login works; anonymous API calls are denied  
- [ ] Cross-tenant read/write denied (pytest)  
- [ ] Default workspace is **not** demo unless `--with-demo`  
- [ ] War Room send + mention produces mock ack (not a live LLM claim)  
- [ ] Connect without credentials stays blocked  
- [ ] Permissions: `delete_post` → `allowed: false`  
- [ ] UI never shows fake “live connected” without credentials  

Optional demo math (only with demo seed): views `64800`, engagement ≈ `6.73%`, reply rate ≈ `76.67%`.

## QA matrix

The 120-scenario sprint results live in [QA_TEST_MATRIX.md](./QA_TEST_MATRIX.md).  
Outcomes are `PASS` / `SKIPPED` / `BLOCKED` — **0 FAIL** on last run. Skips and blocks are honest, not silent green.

## What we do **not** count as pass

| Observation | Correct interpretation |
|-------------|------------------------|
| Connect / OAuth error | Expected without apps → `BLOCKED_EXTERNAL` |
| Playwright not run | `SKIPPED` — install before claiming responsive coverage |

## Related

- [TRACEABILITY.md](./TRACEABILITY.md) — feature → test map  
- [STATUS.md](./STATUS.md) — latest counts  
- [QA_EVIDENCE.md](./QA_EVIDENCE.md) — raw smoke notes  
