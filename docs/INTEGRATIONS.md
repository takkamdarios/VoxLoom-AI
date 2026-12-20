# Integrations

All connectors **start disconnected**. The product must never invent a successful live connection.

## Lifecycle states

| Status | Meaning |
|--------|---------|
| `disconnected` | Not linked |
| `connecting` | Handshake in progress (beacon UI) |
| `authorized_read_only` | Read scopes granted |
| `authorized_write` / `verified_write` | Write scopes granted (strictly gated) |
| `needs_permission` | User/app must grant more scopes |
| `expired` | Token expired — reconnect |
| `failed` | Last attempt failed (see error category) |
| `unavailable` | Provider/config not available here |
| `manual_export` | Human export path only |

The product UI offers **Connect** for the live path only. Simulated “mock connect” is **not** part of the operator experience.

## Provider board

| Provider | Live path | Credentials | Notes |
|----------|-----------|-------------|--------|
| TikTok | OAuth Login Kit v2 + PKCE | `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` | Read-only: `user.info.basic`, `video.list` |
| Instagram | Meta Facebook Login | `META_APP_ID`, `META_APP_SECRET` | Needs IG Business linked to a Page |
| Facebook | Meta Facebook Login | `META_APP_ID`, `META_APP_SECRET` | Page insights read |
| YouTube | Google OAuth + PKCE | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (or `YOUTUBE_*`) | Analytics + channel readonly |
| OpenAI | API key verify | `OPENAI_API_KEY` | Models API probe |
| ChatGPT | Honest unavailable | `CHATGPT_CLIENT_ID`, `CHATGPT_CLIENT_SECRET` | Partner Sign-in required; use OpenAI for models |
| Local AI | HTTP probe | `LOCAL_AI_BASE_URL` | SSRF-guarded |
| Runway | API key verify | `RUNWAY_API_KEY` | Auth probe only (no render pipeline yet) |
| FFmpeg | Local binary | `FFMPEG_PATH` | Connect verifies binary; clip Studio still open |
| WhatsApp | Graph API | `WHATSAPP_ACCESS_TOKEN` (or `WHATSAPP_BUSINESS_TOKEN`), `WHATSAPP_PHONE_NUMBER_ID` | Sender verify |
| Email | SMTP login | `SMTP_HOST`, `SMTP_USERNAME`/`SMTP_USER`, `SMTP_PASSWORD` | Login verify |
| In-app | Local | _(none)_ | Alerts center delivery |

Without credentials → Connect is unavailable until configured in the UI (or via optional server env fallback).

## How Connections Center behaves

**For creators / influencers (social):**  
1. Open **Connections**.  
2. Click **Connect** on TikTok / Instagram / Facebook / YouTube.  
3. Sign in on the provider page and approve access.  
No Client Key / App Secret — those belong to the VoxLoom install, not the creator.

**For API keys (OpenAI, Runway, …):**  
1. Click **Add key**, paste the key (encrypted per workspace).  
2. Connect verifies it.

**For the person deploying VoxLoom:**  
Register official Login Kit / Meta / Google apps once and put `TIKTOK_*`, `META_*`, `GOOGLE_*` in `services/api/.env` (or a secret store). After that, every creator only uses one-click Connect.

**Test connection** runs a measured health ping when a real connection exists.

## Enabling OAuth providers

Do this **outside** chat transcripts; never paste secrets into prompts.

Register these redirect URIs (or set `TIKTOK_REDIRECT_URI` / `META_REDIRECT_URI` / `GOOGLE_REDIRECT_URI`):

- TikTok: `{PUBLIC_API_URL}/connections/oauth/tiktok/callback`
- Instagram: `{PUBLIC_API_URL}/connections/oauth/instagram/callback`
- Facebook: `{PUBLIC_API_URL}/connections/oauth/facebook/callback`
- YouTube: `{PUBLIC_API_URL}/connections/oauth/youtube/callback`

Keep `EXTERNAL_WRITES_ENABLED=false` until read paths are verified. Tokens for OAuth providers are encrypted at rest in `connection_secrets`.

## Related

- [STATUS.md](./STATUS.md) — blockers  
- [SECURITY.md](./SECURITY.md) — token handling  
- [GETTING_STARTED.md](./GETTING_STARTED.md) — local run  
