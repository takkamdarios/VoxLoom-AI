# QA cleanup verification

> **Reader note:** How disposable QA/demo data is kept out of normal startups. Everyday operators can skip this; developers running `qa:seed` should read it. Hub: [README.md](./README.md).

**Date:** 2026-12-20  
**Goal:** Leave the normal application without disposable QA/demo fixture data while preserving the 35 system agents, schema, and automated tests.

## Separation of permanent vs temporary data

| Kind | Mechanism | Default startup |
|------|-----------|-----------------|
| 35 system agents | `python -m app.scripts.bootstrap_agents` / `python -m app.scripts.seed` | Yes — agents only |
| DEMO workspace/user/metrics | `python -m app.scripts.seed --with-demo` or `demo_seed` | **No** (`demo_workspace_enabled` default `False`) |
| Rich QA fixtures | `python -m app.scripts.qa_seed --run-id ID --confirm-test-environment` | **No** — opt-in only |
| Purge | `python -m app.scripts.qa_purge --run-id ID --dry-run` then `--confirm-test-environment` | N/A |
| Verify | `python -m app.scripts.qa_verify_clean` | Read-only |

All QA rows are tagged with `qa_run_id` (conversations, messages, tasks, connections) or identifiable emails/slugs (`qa.*@example.com`, `qa-*-{run_id}`).

## Verified cleanup behaviour (automated)

From `tests/test_qa_matrix.py` L06–L10 and `tests/test_qa_matrix_ui_contract.py` (149 passed / 73 skipped / 0 failed on 2026-12-20 after defect fixes):

- Seed refuses production / missing `--confirm-test-environment`.
- Two runs are isolated; purge of A retains B and the 35-agent roster.
- Purge of A does **not** clear the temporary `__disabled__` marker on `partner` while B still exists; marker clears only when no QA conversations remain.
- After purging all runs: zero residual `qa_run_id` messages/conversations/tasks/connections; `qa_verify_clean` reports `ok: true` with 35 agents.
- Normal `seed` without `--with-demo` creates agents only — no demo login, metrics, or conversations.

## Live/local database note

Pytest uses an in-memory SQLite override and never writes to the developer's Postgres volume.

If a historical DEMO workspace (`slug=demo`, `demo@example.com`) exists from earlier sessions, remove it only after confirming it is that disposable fixture and contains no user-added real content:

```powershell
$env:VOXLOOM_QA_ALLOW="1"
# Inspect first — do not blind-delete:
cd services/api
python -c "from app.db import SessionLocal; from app.models.user import User, Workspace; db=SessionLocal(); print([(w.slug,w.is_demo) for w in db.query(Workspace).all()]); print([(u.email) for u in db.query(User).all()])"
```

Prefer `qa_purge` for run-tagged data. Ask before deleting any workspace that may contain real user work.

## Preserved after cleanup

- 35 `agent_definitions` rows (and registry code)
- Alembic migrations `0001`–`0004`
- Automated tests under `services/api/tests` and `apps/web` vitest
- Legitimate non-demo users/workspaces (untouched by qa_purge)
