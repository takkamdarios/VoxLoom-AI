# Production UI / Connections / Permissions — evidence

> **Reader note:** Sprint evidence for auditors. For day-to-day setup, use [GETTING_STARTED.md](./GETTING_STARTED.md) and [STATUS.md](./STATUS.md). Hub: [README.md](./README.md).

**Date:** 2026-12-20  
**Prompt:** `docs/VoxLoom_AI_Cursor_Production_UI_Connections_and_Permissions_Prompt.md`

## Implemented

| Area | Status | Evidence |
|------|--------|----------|
| Remove phase badges / PhasePage from customer UI | DONE | Accordion nav + `CapabilityGate` only; no P2–P6 chips |
| Accordion sidebar + workspace tabs | DONE | `Sidebar.tsx`, `WorkspaceTabs.tsx`, localStorage per workspace |
| Permissions model + page (no delete actions) | TESTED_MOCK | Migration `0005`; API + UI; `delete_post` check → `allowed: false` |
| Alerts center (header + page) | TESTED_MOCK | `/alerts*`; unread badge; mark read/ack |
| Profile edit + password change | TESTED_MOCK | `PATCH /auth/me/profile`, `POST /auth/me/password` |
| Email change verification | BLOCKED_EXTERNAL | `POST /auth/me/email` → 501 (no mailer) |
| Connections brand icons + health ping | TESTED_MOCK | `ping_ms` / category; brand icons; actions menu |
| Live OAuth | BLOCKED_EXTERNAL | Needs provider apps + credentials |
| Dashboard filters + collapsible panels | TESTED_MOCK | URL-synced filters; empty performance → Connect CTA |
| Demo seed off by default | DONE | Clean owner workspace: `is_demo=false`, `demo_metrics=null` |

## Commands run

```
# API focused production suites
python -m pytest tests/test_profile.py tests/test_permissions.py tests/test_alerts.py tests/test_connection_health.py tests/test_connections.py -q
→ 42 passed

# Web
pnpm exec vitest run
→ 66 passed (12 files)

# Migration
alembic upgrade head  # through 0005 on local Postgres

# Live smoke (API :8011, web proxy)
POST /auth/login owner@example.com → 200
GET /permissions → 200 (19 default actions)
POST /permissions/check delete_post → allowed=false
GET /alerts/unread-count → {"unread":0}
GET /overview → is_demo=false, demo_metrics=null
GET http://localhost:3010/login → 200
POST http://localhost:3010/api/auth/login → 200
```

## External blockers (not claimed live)

1. TikTok / Meta / YouTube / LinkedIn OAuth apps + redirect URIs  
2. OpenAI / Runway live keys (optional paid)  
3. WhatsApp Business sender + templates  
4. SMTP / email verification provider for address change  
5. MinIO / object storage for avatars (initials fallback used)  
6. Playwright browser matrix (UI01 widths) — not installed  

## Cleanup

`qa_verify_clean` → ok, residual 0, agents 35/35. Owner account retained for local tryout (`owner@example.com`).

## Runtime note

If Windows leaves a ghost listener on `:8010`, run API on `:8011` and start web with:

```powershell
$env:VOXLOOM_API_PROXY_ORIGIN="http://127.0.0.1:8011"
pnpm --filter @voxloom/web dev
```
