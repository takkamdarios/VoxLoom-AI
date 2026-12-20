# VoxLoom AI — Test Plan

## Layers

1. **pytest** — unit + API integration (SQLite/Postgres)  
2. **Frontend** — lint, TypeScript, Vitest  
3. **Playwright** — e2e smoke (Phase 1 shell + auth)  
4. **Provider contract tests** — mock fixtures (Phase 3+)  
5. **Security** — tenant isolation, auth denial, secret scan  

## Phase 1 acceptance checks

- [ ] Migrations apply cleanly  
- [ ] Seed creates DEMO workspace + 35 agents  
- [ ] Login works; unauthenticated routes blocked  
- [ ] Cross-tenant read/write denied  
- [ ] DEMO metrics: views 64800, engagement ≈6.73%, reply rate ≈76.67%  
- [ ] Agent list returns 35 unique IDs  
- [ ] Brand Signal Beacon SVG present; reduced-motion respected  
- [ ] Overview/agents/brand routes render without fake "live connected" claims  

## Commands

```powershell
# API
cd services/api
.\.venv\Scripts\Activate.ps1
pytest -q

# Web
pnpm --filter @voxloom/web lint
pnpm --filter @voxloom/web typecheck
pnpm --filter @voxloom/web test
```
