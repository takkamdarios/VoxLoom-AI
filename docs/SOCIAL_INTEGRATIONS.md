# Social integrations — documentation ledger

**Verification date:** 2026-12-20  
**Architecture:** Deployment operator owns developer apps. Influencers only authorize their accounts (one-click OAuth or managed Ayrshare). Failures are isolated per network.

## Official sources (verified)

| Provider | Document | URL |
|----------|----------|-----|
| TikTok | Login Kit Web | https://developers.tiktok.com/docs/en/login-kit-web |
| TikTok | Access tokens | https://developers.tiktok.com/docs/en/oauth-get-a-user-access-token |
| TikTok | Display API | https://developers.tiktok.com/docs/en/display-api-get-started |
| TikTok | Content Posting API | https://developers.tiktok.com/docs/en/content-posting-api-get-started |
| Instagram | Instagram API with Instagram Login | https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/ |
| Facebook | User accounts (Pages) | https://developers.facebook.com/docs/graph-api/reference/user/accounts/ |
| Google | OAuth web server | https://developers.google.com/identity/protocols/oauth2/web-server |
| YouTube | Authentication | https://developers.google.com/youtube/data/guides/authentication |
| YouTube | Analytics reports | https://developers.google.com/youtube/analytics/reference/reports/query |
| WhatsApp | Business Platform overview | https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/ |
| Ayrshare | Business multi-user | https://www.ayrshare.com/docs/multiple-users/api-integration-business |
| Ayrshare | Profile JWT | https://www.ayrshare.com/docs/apis/profiles/generate-jwt |

> TikTok short URLs used in code comments (`/doc/login-kit-web`) resolve to the same Login Kit Web guide.

## Implementation decisions

### Operator vs influencer

- **Operator (deployment):** `TIKTOK_*`, `INSTAGRAM_*`, `META_*`, `GOOGLE_*` / `YOUTUBE_*`, optional `AYRSHARE_*` in environment or secret manager.
- **Influencer / workspace collaborator:** Connect / Disconnect / Ping only. Never paste Client ID, Client Secret, or social passwords.
- **Workspace owner:** Same as influencer for social OAuth. Settings → Social network status is **read-only diagnostics** (redirect URI + configured/missing), not a secret form.

### Native OAuth (strategy A)

| Network | Auth | Redirect | Notes |
|---------|------|----------|-------|
| TikTok | Login Kit Web `https://www.tiktok.com/v2/auth/authorize/` | Dedicated `TIKTOK_REDIRECT_URI` or `{PUBLIC_API_URL}/connections/oauth/tiktok/callback` | Official web guide uses CSRF `state` only (no PKCE). Production URI must be HTTPS. Localhost may require TikTok sandbox / Desktop Login Kit — document honestly; do not invent endpoints. |
| Instagram | Instagram Login (not Facebook Page as a hard requirement) | `INSTAGRAM_REDIRECT_URI` (preferred) | Dedicated App ID/Secret. Do not silently substitute Meta Facebook credentials. |
| Facebook | Facebook Login + Page discovery | `META_REDIRECT_URI` | Paginate `/me/accounts`; **never auto-select** the first Page; require account selection UI. |
| YouTube | Google OAuth web + offline access | `GOOGLE_REDIRECT_URI` | Preserve existing refresh token if a later response omits it. Analytics only when Analytics API scopes are granted. |

### Managed aggregator (strategy B)

- `AYRSHARE_ENABLED=false` by default.
- No paid Ayrshare API calls unless enabled **and** `AYRSHARE_API_KEY` is set.
- Hosted authorization via profile JWT when private key + domain are configured (`live_ayrshare.py`).

### Authorization attempts

- Table `oauth_authorization_attempts` (migration `0008`).
- One-time atomic state consumption; cancel/fail/expire never leaves a permanent `connecting` account.
- Reconnect failure preserves a previously working connection.

### Capability honesty

- Connected ≠ authorization URL generated.
- Connected requires verified external account identity + token validation.
- Capabilities come from **granted** scopes / successful provider checks — not from originally requested scopes alone.
- Publishing / insights remain gated until scopes and provider approvals exist.

## Operator setup checklist

1. Register apps on each provider portal with exact redirect URIs from Settings → Social network status (or `/connections/operator/diagnostics`).
2. Set env vars in `.env` / secret manager (never commit real secrets).
3. Set `PUBLIC_API_URL` / `PUBLIC_WEB_URL` to the live API and web origins.
4. Restart API after credential changes; confirm `/ready` and Connections cards show Connect when configured.
5. For WhatsApp notifications: operator configures Business sender env; influencers add phone + consent under Notifications.
