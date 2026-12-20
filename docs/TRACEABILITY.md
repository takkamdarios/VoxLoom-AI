# Traceability matrix (Phase 0–1 focus)

| Feature | Endpoint / Screen | Test | Phase | Status |
|---------|-------------------|------|-------|--------|
| Health | `GET /health` | `test_health` | 0 | IN_PROGRESS |
| Auth register/login | `/auth/*`, `/login` | `test_auth_*` | 1 | IN_PROGRESS |
| Workspaces | `/workspaces` | `test_workspace_isolation` | 1 | IN_PROGRESS |
| Brand profile | `/brand`, `/brand` UI | `test_brand_profile` | 1 | IN_PROGRESS |
| Vocabulary rules | `/brand/vocabulary` | `test_vocab_rules` | 1 | IN_PROGRESS |
| Agent registry (35) | `/agents`, `/agents` UI | `test_agents_count` | 1 | IN_PROGRESS |
| DEMO dashboard math | `/metrics/demo`, `/overview` | `test_demo_metrics` | 1 | IN_PROGRESS |
| Signal Beacon brand | `public/brand/*` | visual / unit | 1 | IN_PROGRESS |
| App shell routes | all nav routes | e2e smoke | 1 | IN_PROGRESS |
| War Room persist | `/war-room/*`, `/war-room` UI | `test_war_room_*` | 2 | TESTED_MOCK |
| War Room SSE / Atlas graph | — | — | 2 | NOT_STARTED |
| Judge pipeline | review APIs | — | 2 | NOT_STARTED |
| TikTok connector | `/connections/tiktok` | — | 3 | NOT_STARTED |
| FFmpeg render | media worker | — | 4 | NOT_STARTED |
| Scheduler / outbox | jobs | — | 5 | NOT_STARTED |
| Meta/YouTube/SIWC | connectors | — | 6 | NOT_STARTED |
