# Connection Connect audit — live step-by-step

**Date:** 2026-12-20  
**Commit:** `c79fe19`  
**Environment:** local Windows — API `http://127.0.0.1:8010`, Web `http://localhost:3010`  
**Actor:** `owner@example.com` (Local Owner)  
**Workspace:** My Workspace (`b8010064-f24f-4d00-9e18-f6938353d6e2`), role `owner`  
**Machine evidence:** API `/health` ok (`version` 0.2.0, `api_contract_version` 2026-12-20); `/ready` postgres ok, redis ok  
**Raw JSON log:** `docs/CONNECTION_CONNECT_AUDIT.json`

---

## 0. Preconditions checked

| Check | Result |
|-------|--------|
| Docker Postgres `:5433` | Up |
| Redis `:6380` | Up |
| API listen | `127.0.0.1:8010` |
| Web listen | `localhost:3010` with proxy `VOXLOOM_API_PROXY_ORIGIN=http://127.0.0.1:8010` |
| Login | `POST /auth/login` → 200 |
| Operator social env values | **Empty** in `.env` (`TIKTOK_*`, `INSTAGRAM_*`, `META_*`, `GOOGLE_*`, `WHATSAPP_*` keys present as blank lines) |
| Influencer Client ID/Secret forms on Connections | **Absent** (confirmed in browser DOM) |

---

## 1. Baseline — list Connections

**Action:** `GET /connections` with `X-Workspace-Id`  
**HTTP:** 200 — 12 providers returned  

| Provider | Status | Availability | Live usable | Notes |
|----------|--------|--------------|-------------|-------|
| tiktok | disconnected | operator_configuration_required | no | Leftover mock row flag (`is_mock=true`) still present |
| instagram | disconnected | operator_configuration_required | no | No Connect button in UI |
| facebook | disconnected | operator_configuration_required | no | No Connect button in UI |
| youtube | disconnected | operator_configuration_required | no | No Connect button in UI |
| openai | verified_write | available | **yes** | Already live from prior workspace vault key |
| chatgpt | disconnected | user_configuration_required | no | Needs ChatGPT partner credentials |
| local_ai | disconnected | user_configuration_required | no | Needs base URL |
| runway | disconnected | user_configuration_required | no | Needs API key |
| ffmpeg | disconnected | user_configuration_required | no | Needs binary path |
| whatsapp | disconnected | operator_configuration_required | no | Operator Business sender not configured |
| email | disconnected | user_configuration_required | no | Needs SMTP |
| in_app | verified_write | available | **yes** | Already live |

**UI observation (FR locale):** social cards show honest “pas encore disponible… opérateur… vous n’avez pas besoin de Client ID ni de Secret” + “Me prévenir quand c’est disponible”. No secret fields.

---

## 2. Social Connect attempts (native OAuth) — blocked as designed

Each call: `POST /connections/{provider}/connect` body `{"mode":"live"}`.

| Step | Provider | HTTP | Outcome |
|------|----------|------|---------|
| 2.1 | TikTok | **503** | `BLOCKED_EXTERNAL` / `operator_config_required` — “TikTok isn’t available on this VoxLoom. No connection was created.” `missing_credentials: []` (env names **not** leaked to client) |
| 2.2 | Instagram | **503** | Same pattern |
| 2.3 | Facebook | **503** | Same pattern |
| 2.4 | YouTube | **503** | Same pattern |

**Verdict:** Correct. Without operator developer apps filled in deployment env, Connect refuses and creates no account. OAuth redirect to TikTok/Meta/Google was **not** started (no authorization URL). This is not a product bug; it is the expected gate until the operator configures apps.

**Operator diagnostics** (`GET /connections/operator/diagnostics` → 200) listed exact missing env names server-side only, e.g. TikTok missing `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, redirect `http://127.0.0.1:8010/connections/oauth/tiktok/callback` (`redirect_uri_https: false` — expected for local HTTP).

---

## 3. WhatsApp Connect — blocked as designed

| Step | Action | HTTP | Outcome |
|------|--------|------|---------|
| 3.1 | `POST /connections/whatsapp/connect` live | **503** | `operator_config_required` — no Business sender on this install |
| 3.2 | UI | — | Link “Définir le numéro WhatsApp” → Notifications prefs path (influencer phone), not Business token form |
| 3.3 | `GET /notifications/preferences` | 200 | `{"whatsapp": null}` — no phone/consent stored yet |

**Verdict:** Correct separation: influencer phone opt-in ≠ operator Cloud API credentials.

---

## 4. In-app — full live lifecycle (success)

| Step | Action | HTTP | Result |
|------|--------|------|--------|
| 4.1 | `POST /connections/{in_app_id}/test` | 200 | `ok=true`, message “In-app channel healthy.”, `ping_ms=7`, `category=ok`, status remains `verified_write`, `mode=LIVE`, `is_mock=false` |
| 4.2 | `POST …/disconnect` | 200 | status → `disconnected`, `live_usable=false` |
| 4.3 | `POST /connections/in_app/connect` live | 200 | status → `verified_write`, message “In-app notifications connected…” |
| 4.4 | Test again | 200 | healthy, `ping_ms=2`, `category=ok` |

**Verdict:** Only fully proven live Connect path without external developer apps. Honest LIVE mode, not mock.

---

## 5. OpenAI — live test / disconnect / reconnect (success)

| Step | Action | HTTP | Result |
|------|--------|------|--------|
| 5.1 | Test existing connection | 200 | “OpenAI API key verified.”, `ping_ms≈1333`, `category=ok` |
| 5.2 | Disconnect | 200 | `disconnected` |
| 5.3 | Connect live again | 200 | `verified_write` again — key resolved from **workspace encrypted vault** (root `.env` `OPENAI_API_KEY` is blank) |
| 5.4 | UI Actions → Tester | — | Notice “OpenAI : OpenAI API key verified.” |

**Verdict:** Live health check against OpenAI succeeded. Reconnect works from vaulted BYOK without re-pasting. No false Connected without a working key path.

---

## 6. BYOK tools without credentials — blocked

| Step | Provider | HTTP | Outcome |
|------|----------|------|---------|
| 6.1 | ChatGPT | 503 | `user_config_required`, missing `CHATGPT_CLIENT_ID`, `CHATGPT_CLIENT_SECRET` — “add your key in Connections first. No connection was created.” |
| 6.2 | Local AI | 503 | missing `LOCAL_AI_BASE_URL` |
| 6.3 | UI “Ajouter une clé” | — | Opens encrypted credential modal (PasswordField). Cancelled without saving — no fake connection created |

**Verdict:** Correct. Connect without keys is refused; Configure modal is the honest path.

---

## 7. TikTok leftover mock row cleanup

| Step | Action | HTTP | Result |
|------|--------|------|--------|
| 7.1 | Disconnect leftover TikTok account id | 200 | Message “Disconnected.” Catalog remains `disconnected` |

**Note:** Final list still reports `is_mock=true` on the TikTok catalog merge for this workspace. Status is disconnected / not live_usable — not presented as Connected — but the mock flag residue is a minor honesty cleanup candidate for a later patch.

---

## 8. Settings → Social network status (diagnostics)

**URL:** `/settings/networks`  
**Observed:** Diagnostic-only surface (no Client Secret paste forms for influencers). Redirect URIs and operator-config messaging; aligns with operator/env architecture.

---

## 9. Final connection matrix (after all steps)

| Provider | Status | Live usable | Availability |
|----------|--------|-------------|--------------|
| tiktok | disconnected | no | operator_configuration_required |
| instagram | disconnected | no | operator_configuration_required |
| facebook | disconnected | no | operator_configuration_required |
| youtube | disconnected | no | operator_configuration_required |
| **openai** | **verified_write** | **yes** | available |
| chatgpt | disconnected | no | user_configuration_required |
| local_ai | disconnected | no | user_configuration_required |
| runway | disconnected | no | user_configuration_required |
| ffmpeg | disconnected | no | user_configuration_required |
| whatsapp | disconnected | no | operator_configuration_required |
| email | disconnected | no | user_configuration_required |
| **in_app** | **verified_write** | **yes** | available |

---

## 10. Findings summary

### Working as intended
1. Stack health/ready and session login.  
2. No influencer Client Key/Secret forms for social OAuth.  
3. Social Connect hard-blocked with `BLOCKED_EXTERNAL` when operator env empty — no fake Connected.  
4. In-app Connect / Test / Disconnect / Reconnect fully live.  
5. OpenAI Test / Disconnect / Reconnect live via vault.  
6. BYOK without keys refused; Configure modal present.  
7. WhatsApp steered to phone preferences, not Business tokens.  
8. Operator diagnostics expose missing env names only on the operator endpoint, not on the influencer list for social.

### External blockers (not application defects)
To unlock real TikTok / Instagram / Facebook / YouTube one-click Connect, the **deployment operator** must:

1. Create official apps and register exact redirect URIs from `/connections/operator/diagnostics`.  
2. Set non-empty `TIKTOK_*`, `INSTAGRAM_*`, `META_*`, `GOOGLE_*` / `YOUTUBE_*` in the API environment (or secret manager).  
3. Prefer HTTPS callbacks for production TikTok Login Kit Web.  
4. Restart API after credential changes.  
5. Then click Connect per network and complete provider consent.

Docs: `docs/SOCIAL_INTEGRATIONS.md`.

### Minor follow-ups
- TikTok catalog may retain `is_mock=true` after disconnect of a legacy mock row while remaining disconnected.  
- Local redirect URIs are HTTP (`redirect_uri_https: false`) — fine for localhost; TikTok production requires HTTPS.  
- Ayrshare path remains opt-in (`AYRSHARE_ENABLED` false) — no paid calls made during this audit.

---

## 11. Step chronology (operator checklist style)

1. Confirmed Docker + API + web up.  
2. Logged in as workspace owner.  
3. Listed all 12 connection cards (API + UI).  
4. Attempted TikTok / Instagram / Facebook / YouTube / WhatsApp live Connect → each **503 blocked**, zero accounts created.  
5. Tested In-app → healthy.  
6. Disconnected In-app → disconnected.  
7. Reconnected In-app → verified_write.  
8. Retested In-app → healthy.  
9. Tested OpenAI → verified.  
10. Disconnected OpenAI → disconnected.  
11. Reconnected OpenAI from vault → verified_write.  
12. UI Test OpenAI → success notice.  
13. Attempted ChatGPT / Local AI Connect without keys → blocked.  
14. Opened BYOK “Add key” modal → cancelled (no save).  
15. Cleared leftover TikTok mock disconnect.  
16. Reviewed operator diagnostics + networks diagnostics page.  
17. Captured final matrix + this report + JSON evidence.

**Overall audit verdict:** Connection machinery behaves honestly. Live Connect that can succeed on this install: **In-app** and **OpenAI** (vault). Social networks correctly refuse until operator apps are configured — they are **not** falsely Connected.
