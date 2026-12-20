# ADR 0002 — Stack choices

## Status

Accepted

## Decision

| Layer | Choice |
|-------|--------|
| Frontend | Next.js App Router + TypeScript + Tailwind |
| Backend | FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 |
| Database | PostgreSQL (+ optional pgvector later) |
| Jobs | Redis + Celery |
| Charts | Recharts |
| Motion | CSS / SVG (+ Motion when justified) |

### Local ports (conflict-safe on Windows)

| Service | Port |
|---------|------|
| Web | `3010` |
| API | `8010` (fallback `8011`) |
| Postgres | `5433` |
| Redis | `6380` |
| MinIO | `9000` |

## Rationale

- Matches the master product prompt’s recommended stack.  
- Non-default DB/Redis ports avoid colliding with other local projects on Windows.  
- TypeScript + Pydantic keep contracts checkable across the rewrite boundary.

## Consequences

Operators must remember **5433/6380**, not 5432/6379.  
If API port 8010 is ghost-occupied, use 8011 and set `VOXLOOM_API_PROXY_ORIGIN` — see [GETTING_STARTED.md](../GETTING_STARTED.md).

## See also

- [ARCHITECTURE.md](../ARCHITECTURE.md)  
- [ADR 0001 — Modular monolith](./0001-modular-monolith.md)  
