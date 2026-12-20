# Social integrations — Ayrshare (production path)

**Effective architecture:** VoxLoom uses **Ayrshare** as the centralized social media API for TikTok, Instagram, Facebook, and YouTube.

Native TikTok / Meta / Google OAuth app Connect is **deprecated** and no longer used for creator Connect.

## Operator configuration

Server-side only (never collected from influencers):

```env
AYRSHARE_API_KEY=
AYRSHARE_LINK_MODE=grid
VOXLOOM_PUBLIC_ORIGIN=https://your-app.example
VOXLOOM_PUBLIC_API_URL=https://api.your-app.example
```

- `AYRSHARE_LINK_MODE=grid` — default hosted Link Sessions (`allowedSocial` per network).
- `AYRSHARE_LINK_MODE=connect` — Direct Connect when Max Pack is entitled; on Ayrshare code **504**, VoxLoom falls back to grid.
- Deprecated: `AYRSHARE_PRIVATE_KEY`, `AYRSHARE_DOMAIN`, `generateJWT` — do not use.

No automatic Ayrshare subscription purchase. Without `AYRSHARE_API_KEY`, Connect returns honest `BLOCKED_EXTERNAL` / `operator_config_required`.

## Creator experience

1. Click **Connect** on TikTok / Instagram / Facebook / YouTube.
2. VoxLoom provisions an Ayrshare user profile for the workspace (first social connect only).
3. VoxLoom creates a network-specific **Link Session**.
4. Creator completes authorization in a popup (or full tab if blocked).
5. UI polls `GET /connections/sessions/{id}?verify=true`.
6. Card shows Connected only after `/user` confirms the account is linked.

Creators never enter Client ID, Client Secret, or redirect URIs.

## Internal API surface

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/connections` | Catalog + status |
| POST | `/connections/{platform}/connect` | Start Link Session |
| POST | `/connections/{platform}/link-session` | Alias of connect (social) |
| GET | `/connections/sessions/{id}` | Poll / verify session |
| POST | `/connections/{id}/verify` | Re-sync from Ayrshare `/user` |
| POST | `/connections/{id}/sync` | Alias of verify |
| POST | `/connections/{id}/reconnect` | New Link Session |
| POST | `/connections/{id}/disconnect` | Unlink + local disconnect |
| GET | `/connections/{id}/capabilities` | Capability list |
| POST | `/social/publish` | Validate/publish via Ayrshare |
| POST | `/social/analytics` | Account analytics |
| POST | `/social/comments` | Comments |
| POST | `/social/comments/reply` | Reply |
| POST | `/webhooks/ayrshare/{profile_reference}` | Signed webhooks |

## Legacy native OAuth

Existing native tokens **cannot** be converted into Ayrshare authorizations. Affected cards request reconnection through Ayrshare. Callback routes under `/connections/oauth/...` remain for older installs but are not used by the product Connect button.

## Data model

- `social_provider_profiles` — encrypted Ayrshare `profileKey` per workspace
- `social_link_sessions` — Link Session audit trail
- `ayrshare_webhook_events` — deduped `hookId` deliveries
- `connection_accounts` — per-network card state (`metadata.aggregator = "ayrshare"`)
