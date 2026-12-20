# VoxLoom AI — Architecture

## Style

Modular monolith with separate worker processes (not 35 microservices).

```
apps/web              Next.js App Router UI
services/api          FastAPI REST + SSE
services/worker       Celery (AI / media / delivery queues)
packages/brand        SVG + design tokens
packages/contracts    Shared OpenAPI-aligned types (TS)
infra/compose         Local Docker services
```

## Data

- PostgreSQL is source of truth  
- Redis for Celery broker/result  
- MinIO for media objects  
- Optional pgvector for scoped creator memory (later)

## Auth & tenancy

- Local email/password sessions (Phase 1); OIDC optional later  
- Workspaces + memberships with roles: owner, editor, moderator, analyst, admin  
- Every query filtered by `workspace_id`; cross-tenant access denied  

## Agents

- Shared runtime; distinct prompt/persona + tool allowlists per agent  
- Typed task events; policy/approval/execution services enforce independently  
- Orchestration via explicit state graph (LangGraph or equivalent) starting Phase 2  

## Real-time

- SSE (primary) with event IDs + reconnect; polling fallback  

## Security baseline

- No secrets in repo; server-side token encryption  
- CSRF / CORS / secure cookies  
- Fail-closed policy for public writes  
- Prompt injection treated as untrusted data at tool/policy layer  

## ADRs

See `docs/adr/`.
