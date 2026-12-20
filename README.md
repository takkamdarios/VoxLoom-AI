<p align="center">
  <img src="./brand/readme-banner.svg" alt="VoxLoom AI — Signal Beacon" width="100%"/>
</p>

<p align="center">
  <strong>Multi-tenant AI social-media OS</strong> · virtual digital marketing agency<br/>
  Brand mark: <em>Signal Beacon</em> (logo option 05) · Product name: <code>VoxLoom AI</code>
</p>

<p align="center">
  <img src="./brand/readme-signal-strip.svg" alt="Animated signal strip" width="72%"/>
</p>

<p align="center">
  <a href="#quick-start"><img src="https://img.shields.io/badge/local-Next.js%20%2B%20FastAPI-00D9DA?style=for-the-badge&labelColor=090E18" alt="Stack"/></a>
  <a href="#signal-map"><img src="https://img.shields.io/badge/agents-35%20seeded-10E59A?style=for-the-badge&labelColor=090E18" alt="Agents"/></a>
  <a href="#honest-signal-strength"><img src="https://img.shields.io/badge/live%20OAuth-BLOCKED__EXTERNAL-FBBF24?style=for-the-badge&labelColor=090E18" alt="Honesty"/></a>
  <a href="./docs/STATUS.md"><img src="https://img.shields.io/badge/status-IN__PROGRESS-94A3B8?style=for-the-badge&labelColor=090E18" alt="Status"/></a>
</p>

---

### Why this repo reads differently

Most READMEs promise a finished platform. This one ships a **working local OS** and labels every unfinished wire with the same honesty the product UI uses — mock never masquerades as live.

| Beacon color | Meaning |
|:---:|:---|
| 🟢 emerald | `TESTED_MOCK` / local verified |
| 🔵 cyan | shipping surface (UI + API) |
| 🟡 amber | `BLOCKED_EXTERNAL` — needs real credentials |
| ⬛ slate | `NOT_IMPLEMENTED` — intentionally dark |

---

## Signal map

Where energy actually flows today:

```mermaid
%%{init: {'theme':'dark', 'themeVariables': { 'primaryColor':'#111827', 'primaryTextColor':'#F8FAFC', 'primaryBorderColor':'#00D9DA', 'lineColor':'#10E59A', 'secondaryColor':'#172033', 'tertiaryColor':'#090E18'}}}%%
flowchart LR
  U(["Operator"]) --> W["Next.js · :3010"]
  W -->|"/api rewrite"| A["FastAPI · :8010/8011"]
  A --> P[("Postgres")]
  A --> R[("Redis")]
  A --> WR["War Room · SSE"]
  A --> CX["Connections · provider catalog"]
  A --> RBAC["Permissions · 19 actions"]
  CX -.->|"live OAuth"| X{{"BLOCKED_EXTERNAL"}}

  style X fill:#201B12,stroke:#FBBF24,color:#F8FAFC
  style WR fill:#111827,stroke:#00D9DA,color:#F8FAFC
  style CX fill:#111827,stroke:#10E59A,color:#F8FAFC
```

<details>
<summary><strong>🛰️ Channels on air</strong> — expand for what each surface actually does</summary>

<br/>

| Channel | What you get | Honesty |
|--------|--------------|---------|
| **War Room** | 3-panel collab, @mentions, sequences, SSE/poll, pin/archive | Mock agent acks — Atlas graph not live |
| **Connections** | Brand icons, health ping, Connect when credentials exist | Disconnected until real OAuth apps are configured |
| **Permissions** | 19 actions, no `delete_*`, frontend gates | Local RBAC `TESTED_MOCK` |
| **Alerts / Profile** | Unread feed, locale EN/FR, Dark / White / Gold | Working against local API |
| **Overview** | Filters, collapsible panels, Connect CTA when empty | No fake demo metrics by default |
| **Agents** | **35** seeded specialists | Registry live locally |

</details>

---

## Quick start

Full walkthrough (troubleshooting included): **[docs/GETTING_STARTED.md](./docs/GETTING_STARTED.md)**

> Windows PowerShell · prefers a free API port (8010, else 8011)

```powershell
Copy-Item .env.example .env
pnpm install
docker compose -f infra/compose/docker-compose.yml up -d postgres redis minio

cd services/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

Second terminal:

```powershell
# If API landed on 8011:
# $env:VOXLOOM_API_PROXY_ORIGIN="http://127.0.0.1:8011"
pnpm --filter @voxloom/web dev
```

Or one-shot helper: [`scripts/dev-up.ps1`](./scripts/dev-up.ps1)

| Surface | URL |
|---------|-----|
| Web | http://localhost:3010 |
| API docs | http://localhost:8010/docs · or `:8011` |
| Health | `/health` on the API port |

**Dev owner** (no demo metrics workspace by default)

```
owner@example.com
owner-change-me
```

<details>
<summary><strong>🧪 Disposable fixtures</strong> — never for normal startup</summary>

```powershell
pnpm db:seed -- --with-demo
pnpm qa:seed -- --run-id qa_local_1 --confirm-test-environment
pnpm qa:purge -- --run-id qa_local_1 --confirm-test-environment
pnpm qa:verify-clean
```

</details>

---

## Stack constellation

```text
   ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
   │  Next.js 15  │────▶│   FastAPI    │────▶│  PostgreSQL  │
   │  Tailwind    │     │  SQLAlchemy  │     │  (+pgvector) │
   └──────────────┘     └──────┬───────┘     └──────────────┘
                               │
                    ┌──────────┼──────────┐
                    ▼          ▼          ▼
                 Redis      Celery*    MinIO / S3*
                              * jobs & media workers — see gaps
```

- **Frontend:** Next.js (App Router) · React · TypeScript · Tailwind
- **Backend:** FastAPI · SQLAlchemy · Alembic · Pydantic
- **Runtime:** Docker Compose (Postgres · Redis · MinIO when available)

---

## Honest signal strength

Live connectors, publishing, and paid AI calls stay **disconnected** until credentials and authorization are verified.

| Area | Status | Notes |
|------|--------|-------|
| Atlas orchestration graph | `NOT_IMPLEMENTED` | Mentions → deterministic mock acks only |
| Judge / Lexis / Guardian pipeline | `NOT_IMPLEMENTED` | Review gates not wired yet |
| Playwright responsive widths | `NOT_IMPLEMENTED` | Browser matrix not installed/run |
| FFmpeg media pipeline | `NOT_IMPLEMENTED` | Local render worker not shipped |
| Scheduler / outbox jobs | `NOT_IMPLEMENTED` | No durable job runner yet |
| Live OAuth (TikTok, Meta, YouTube, …) | `BLOCKED_EXTERNAL` | Needs approved apps + credentials |
| Email verification (change address) | `BLOCKED_EXTERNAL` | No SMTP/mailer configured |
| Avatar upload storage | `BLOCKED_EXTERNAL` | Initials fallback until object storage |
| Connections Center (live OAuth) | `BLOCKED_EXTERNAL` | Needs approved provider apps + credentials |
| Permissions / alerts / profile | `TESTED_MOCK` | Working against local API |

---

## Documentation

Start at the **[docs hub](./docs/README.md)** — written for new teammates, not as a sprint diary.

| Start here | Why |
|------------|-----|
| [Getting started](./docs/GETTING_STARTED.md) | Run the stack locally (step-by-step) |
| [Product spec](./docs/PRODUCT_SPEC.md) | What VoxLoom is (and is not) |
| [Architecture](./docs/ARCHITECTURE.md) | How web → API → data fit |
| [Status](./docs/STATUS.md) | What works / mock / blocked **today** |
| [Integrations](./docs/INTEGRATIONS.md) | Connectors + honesty rules |
| [Test plan](./docs/TEST_PLAN.md) | How to verify a change |
| [Traceability](./docs/TRACEABILITY.md) | Feature → code → test map |

QA evidence packs (`docs/QA_*`) and Cursor prompt archives are optional; the hub explains when to open them.

<p align="center">
  <img src="./brand/signal-beacon.svg" width="88" alt="Signal Beacon"/>
  <br/>
  <sub>Signal Beacon · weave carefully · ship honestly</sub>
</p>
