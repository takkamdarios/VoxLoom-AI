# VoxLoom AI — Ayrshare remediation report

**Date:** 2026-12-20  
**Scope:** Replace native social OAuth with centralized Ayrshare; repair connections, publishing surface, webhooks, tests, docs.

## Verdict

| Area | Status |
|------|--------|
| Ayrshare client + Link Sessions | **IMPLEMENTED_AND_MOCK_TESTED** |
| Multi-tenant profile provisioning | **IMPLEMENTED_AND_MOCK_TESTED** |
| Social Connect (TikTok / IG / FB / YouTube) | **IMPLEMENTED_AND_MOCK_TESTED** — live blocked without `AYRSHARE_API_KEY` |
| Publish / analytics / comments API | **IMPLEMENTED_AND_MOCK_TESTED** — writes gated by `EXTERNAL_WRITES_ENABLED` |
| Webhooks (HMAC + dedupe) | **IMPLEMENTED_AND_MOCK_TESTED** |
| Live end-to-end social linking | **EXTERNALLY_BLOCKED** — needs operator Ayrshare API key + plan |
| Dashboard live analytics charts | **PARTIALLY_VERIFIED** — `/social/analytics` wired; UI still capability-gated |
| Full agent tool execution vs Ayrshare | **PARTIALLY_VERIFIED** — publish path exists; agent tool bindings incomplete |
| LoomCircle / global nav polish | **PARTIALLY_VERIFIED** — LoomCircle already canonical; Connections tabs added |

**Production readiness:** Not 100%. Social Connect is production-shaped and honestly gated. Live Linked-account verification requires operator credentials.

---

## Defects discovered → corrected

1. **Ayrshare was JWT stub only** → Replaced with Link Sessions client (`profiles`, `link-sessions`, `user`, `post`, analytics, comments, webhooks).
2. **Native OAuth was primary Connect path** → Social Connect now provisions workspace profile + Link Session; returns `authorization_url` + `link_session_id`.
3. **Creators could hit operator env gaps for TIKTOK_*/META_*/GOOGLE_*** → Social `live_env` is now `AYRSHARE_API_KEY` only.
4. **No profile-key persistence** → `social_provider_profiles` with encrypted profile key (Fernet).
5. **No session polling API** → `GET /connections/sessions/{id}?verify=true`.
6. **No publish/comment/webhook routes** → `/social/*` and `/webhooks/ayrshare/{ref}`.
7. **Docs still dual-strategy** → `docs/SOCIAL_INTEGRATIONS.md` rewritten for Ayrshare-first.
8. **QA matrix assumed native OAuth + no publish** → Updated for Ayrshare + `/social/publish`.

---

## Obsolete social path (demoted)

- Native adapters remain in tree for legacy callback compatibility (`live_tiktok.py`, `live_meta.py`, `live_youtube.py`, `oauth_flow.py`) but are **not** registered for Connect.
- Registry maps social → `AyrshareSocialAdapter`.
- Legacy native tokens cannot be converted — cards request Ayrshare reconnect.

---

## Implemented Ayrshare endpoints (client)

| Operation | Path |
|-----------|------|
| Create profile | `POST /profiles` |
| List profiles | `GET /profiles` |
| User / accounts | `GET /user` |
| Create Link Session | `POST /profiles/link-sessions` |
| Get / delete session | `GET|DELETE /profiles/link-sessions/{id}` |
| Unlink social | `DELETE /profiles/social` |
| Validate / post | `POST /validate/post`, `POST /post` |
| Analytics | `POST /analytics/social`, `POST /analytics/post` |
| History | `GET /history/{platform}` |
| Comments / reply | `GET /comments/{id}`, `POST /comments/reply/{id}` |
| Webhook register | `POST /hook/webhook` |
| Ping | `GET /user` (primary) |

---

## Files added / heavily modified (summary)

**Added:**  
`services/api/app/services/ayrshare/*`, `models/ayrshare.py`, `alembic/versions/0010_ayrshare_profiles.py`, `routers/webhooks.py`, `routers/social.py`, `providers/live_ayrshare_social.py`, `tests/test_ayrshare_*.py`, `scripts/check_integrations.py`, `docs/SOCIAL_INTEGRATIONS.md`, `docs/AYRSHARE_REMEDIATION_REPORT.md`

**Modified:**  
`config.py`, `providers/base.py`, `registry.py`, `live_ayrshare.py`, `provider_creds.py`, `routers/connections.py`, `main.py`, Connections UI + i18n, `.env.example`, QA matrix / provider credential tests

---

## Test results (API)

- Full suite after remediation: **247 passed**, **88 skipped** (legacy native OAuth attempt tests skipped; Ayrshare Link Session tests cover Connect)
- Migration `0010` applied successfully against local Postgres
- No live Ayrshare calls in CI (mocked HTTP only)
- Frontend contract: Connections sessions / verify / reconnect paths aligned with OpenAPI

---

## Operator activation

1. Create an Ayrshare account with multi-user / profiles entitlement.  
2. Set `AYRSHARE_API_KEY`, `AYRSHARE_LINK_MODE=grid`, `VOXLOOM_PUBLIC_ORIGIN` (HTTPS in production).  
3. Run migration `0010_ayrshare_profiles`.  
4. Restart API.  
5. Creator: Connections → Social → Connect → complete Link Session → poll verifies Connected.  
6. Optional: register webhooks to `https://<api>/webhooks/ayrshare/<refId>` with per-profile signing secret.  
7. Enable `EXTERNAL_WRITES_ENABLED=true` only when ready to publish for real.

```bash
python scripts/check_integrations.py --provider ayrshare --read-only
```

---

## Remaining external requirements

- Valid **Ayrshare API key** and plan (profiles + linking; Max Pack only if using `connect` mode).  
- Public HTTPS origin for production Link Session `origin` / `redirect`.  
- Linked social accounts on each network for LIVE_VERIFIED publishing.  
- Optional: WhatsApp Business messaging entitlement if using Ayrshare WhatsApp.

---

## Honest readiness categories used above

`LIVE_VERIFIED` · `IMPLEMENTED_AND_MOCK_TESTED` · `PARTIALLY_VERIFIED` · `EXTERNALLY_BLOCKED` · `FAILED` · `NOT_IMPLEMENTED`
