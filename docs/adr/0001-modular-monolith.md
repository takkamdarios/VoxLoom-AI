# ADR 0001 — Modular monolith

## Status

Accepted

## Context

VoxLoom AI needs 35 specialized agents, many domain modules, and workers for AI / media / delivery. Splitting into microservices too early would multiply ops cost (deployments, tracing, local setup) before product-market fit.

## Decision

Ship a **modular monolith**:

- One FastAPI service with clear domain packages  
- Separate Celery worker processes when jobs need isolation  
- One Next.js frontend  

Agents are personas + tool allowlists on a shared runtime — not 35 deployable services.

## Consequences

**Good:** Simple Compose; transactional consistency; faster local onboarding ([GETTING_STARTED.md](../GETTING_STARTED.md)).  
**Trade-off:** Extract bounded contexts later if scale or team boundaries demand it — do not pretend the monolith is permanent dogma.

## See also

- [ARCHITECTURE.md](../ARCHITECTURE.md)  
- [ADR 0002 — Stack choices](./0002-stack-choices.md)  
