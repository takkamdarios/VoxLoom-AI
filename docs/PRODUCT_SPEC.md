# Product specification

## One-sentence pitch

**VoxLoom AI** is a multi-tenant AI social-media operating system and virtual digital marketing agency: humans steer; specialized agents research, draft, review, schedule, and report.

- Product name (exact): `VoxLoom AI`  
- Brand mark: **Signal Beacon** (logo option 05)  
- Former internal name “Social Inovasion” is **not** used in the product UI  

## Who it is for

| Persona | Need |
|---------|------|
| Solo creator / influencer | One workspace, clear approvals, honest metrics |
| Creator + editor / CM | Shared War Room, role-aware permissions |
| Small business | Brand voice + scheduled presence (roadmap) |
| Agency | Multiple client workspaces, isolation by design |

## Product principles

1. **Human approval** for consequential actions (publish, spend, external writes).  
2. **Honesty over polish** — empty beats fake zeros; mock never looks like live.  
3. **Tenant isolation** — every row and event belongs to a workspace.  
4. **Capability gates** — unfinished surfaces stay gated or empty, not lied about.  
5. **EU-ready posture** — privacy by design; legal certification is human work ([PRIVACY.md](./PRIVACY.md)).

## Brand

| Token | Value |
|-------|--------|
| Emblem | Emerald four-point concave diamond + cyan echo arcs |
| Wordmark | VoxLoom AI |
| Midnight bg | `#090E18` |
| Cyan | `#00D9DA` |
| Emerald | `#10E59A` |
| Default TZ | `Europe/Brussels` |
| Locales shipped | English + French |

Themes in the app: **Dark**, **White**, **Gold**.

## Core workflows (target)

These describe the **product intent**. See [STATUS.md](./STATUS.md) for what is actually shipping.

1. Audience feedback → cluster → verify trend → concept → media → QA → approve → schedule → analytics  
2. Comment → ingest → classify → draft reply / escalate → approve → receipt  
3. Strategic brief → calendar → experiment → post-age comparison  
4. War Room `@Scribe` / `@Judge` / … → task graph → review  
5. Policy change (vocab / privacy / pause) → invalidate conflicting pending actions  

## What ships locally today (operator view)

| Surface | Operator experience |
|---------|---------------------|
| Auth | Register / login; owner seed for local dev |
| Overview | Filters + panels; Connect CTA when empty |
| Agents | Browse 35 specialists |
| War Room | 3-panel collaboration; mentions; pin/archive; SSE |
| Connections | Mock connect lifecycle; live OAuth blocked without apps |
| Permissions | View/check 19 actions (no delete actions) |
| Alerts | Unread badge + feed |
| Profile / Settings | Name, locale, theme, password |
| Brand | Profile + vocabulary rules |

## Honesty rules (product law)

| Rule | Example |
|------|---------|
| Demo metrics only in labeled DEMO workspaces | Default owner workspace has **no** fake charts |
| Missing live data ≠ zero | Show unavailable / connect CTA |
| Connectors show verified capability states only | Disconnected until real OAuth succeeds |
| No password collection for social / ChatGPT | OAuth / official APIs only when enabled |
| Never claim `VERIFIED_LIVE` without evidence | Status vocabulary is shared with docs |

## Feature inventory vs vision

| Capability | Spec intent | Local truth |
|------------|-------------|-------------|
| Multi-tenant shell | Required | `TESTED_MOCK` |
| 35-agent workforce | Required | Registry `TESTED_MOCK`; orchestration partial |
| War Room | Required | UX + API `TESTED_MOCK`; graph `NOT_IMPLEMENTED` |
| Live social | Required eventually | `BLOCKED_EXTERNAL` |
| Media studio | Required eventually | `NOT_STARTED` |
| Scheduler | Required eventually | `NOT_STARTED` |
| Review Judge (≥90) | Required eventually | `NOT_STARTED` |

## Related docs

- [ROADMAP.md](./ROADMAP.md) — phased delivery  
- [STATUS.md](./STATUS.md) — current truth  
- [INTEGRATIONS.md](./INTEGRATIONS.md) — connectors  
- [GETTING_STARTED.md](./GETTING_STARTED.md) — run locally  
