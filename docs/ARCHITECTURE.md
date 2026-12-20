# Architecture

VoxLoom AI is a **modular monolith**: one deployable API, one web app, optional workers — **not** 35 microservices.

## System diagram

```text
┌─────────────────────────────────────────────────────────────┐
│  apps/web  (Next.js App Router · :3010)                     │
│  Cookie session · /api rewrite · CapabilityGate · i18n      │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP (same origin /api)
┌───────────────────────────▼─────────────────────────────────┐
│  services/api  (FastAPI · :8010 or :8011)                   │
│  Auth · Workspaces · War Room · Connections · Permissions   │
│  Alerts · Agents · Metrics · Brand                          │
└─┬───────────────┬───────────────┬───────────────────────────┘
  │               │               │
  ▼               ▼               ▼
Postgres       Redis          (later) Celery worker
:5433          :6380          services/worker
source of      broker /       AI · media · delivery queues
truth          cache
                  │
                  ▼
               MinIO / S3   (media — often blocked locally)
```

## Repository layout

| Path | Responsibility |
|------|----------------|
| `apps/web` | UI: shell, War Room, Connections, settings |
| `services/api` | REST + SSE, migrations, seeds, pytest |
| `services/worker` | Celery stubs for future jobs |
| `packages/brand` | Signal Beacon SVG + design tokens |
| `packages/contracts` | Shared TS types aligned to API |
| `infra/compose` | Local Postgres, Redis, MinIO |
| `docs/` | Product + engineering docs (start at [README.md](./README.md)) |
| `scripts/` | Dev helpers (`dev-up.ps1`) |

## Request path (everyday)

1. Browser loads Next.js on **3010**.  
2. Client calls `/api/...` (relative).  
3. Next.js rewrites to `VOXLOOM_API_PROXY_ORIGIN` (FastAPI).  
4. API authenticates the **HttpOnly** session cookie.  
5. Workspace-scoped routes require a valid workspace context.  
6. SQLAlchemy queries always filter by `workspace_id`.

## Auth and tenancy

| Concept | Behavior |
|---------|----------|
| Session | HttpOnly cookie (`voxloom_session` by default) |
| Roles | `owner`, `editor`, `moderator`, `analyst`, `admin` |
| Isolation | Cross-tenant reads/writes denied (pytest covered) |
| Permissions | Explicit action matrix (19 defaults; **no** `delete_*`) |

OIDC / “Sign in with ChatGPT” are future options — local email/password is what runs today.

## Agents

- **35** specialist definitions live in the database (seed/bootstrap).  
- Shared runtime; distinct persona + tool allowlists per agent.  
- War Room `@mentions` currently produce **deterministic mock acknowledgements**.  
- Full Atlas/Sentinel graph orchestration is **not implemented** yet.

## Real-time

| Channel | Use |
|---------|-----|
| SSE | Primary War Room event stream (`/war-room/.../events`) |
| Polling | Fallback when SSE is unavailable |

Events carry IDs so clients can reconnect without gaps (best-effort).

## Connections honesty

Provider adapters expose a lifecycle (`disconnected` → `connecting` → …).  
The product UI connects via the **live** path only. Without credentials, Connect returns `BLOCKED_EXTERNAL` and nothing is marked connected.

Details: [INTEGRATIONS.md](./INTEGRATIONS.md).

## Security baseline (architecture view)

- Secrets only in `.env` / environment — never in the repo.  
- Server-side encryption for tokens when connectors land.  
- CORS allowlist; CSRF-minded cookie settings.  
- Fail-closed for public / external writes (`EXTERNAL_WRITES_ENABLED=false` by default).  
- Prompt injection treated as untrusted data at the tool/policy layer.

More: [SECURITY.md](./SECURITY.md).

## Design records

Long-lived decisions live in [adr/](./adr/):

- [0001 — Modular monolith](./adr/0001-modular-monolith.md)  
- [0002 — Stack choices](./adr/0002-stack-choices.md)
