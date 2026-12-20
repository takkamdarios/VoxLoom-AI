# ADR 0002 — Stack choices

## Status

Accepted

## Decision

- Frontend: Next.js App Router + TypeScript + Tailwind  
- Backend: FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2  
- DB: PostgreSQL  
- Jobs: Redis + Celery  
- Charts: Recharts  
- Animation: CSS/SVG + Motion where justified  
- Ports (local): web 3010, API 8010, Postgres 5433, Redis 6380, MinIO 9000  

## Rationale

Matches master prompt recommendations; conflict-safe ports for Windows concurrent projects.
