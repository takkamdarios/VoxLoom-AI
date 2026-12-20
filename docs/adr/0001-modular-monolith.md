# ADR 0001 — Modular monolith

## Status

Accepted

## Context

VoxLoom AI needs 35 specialized agents, many domain modules, and workers for AI/media/delivery. Microservices would multiply operational cost prematurely.

## Decision

Ship a modular monolith: one FastAPI service with domain packages, plus separate Celery worker processes and a Next.js frontend.

## Consequences

Simpler local Docker Compose and transactional consistency; can extract services later if needed.
