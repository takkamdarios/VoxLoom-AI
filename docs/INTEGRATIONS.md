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

| Provider | Target phase | Current | Notes |
|----------|--------------|---------|--------|
| In-app alerts | 5 / prod sprint | `TESTED_MOCK` / live Connect | In-app **Connect** works without OAuth; SMTP email change blocked |
| TikTok | 3 | `BLOCKED_EXTERNAL` | Needs app + credentials; read-only first when live |
| Meta (IG/FB) | 6 | `BLOCKED_EXTERNAL` | Needs app + credentials |
| YouTube | 6 | `BLOCKED_EXTERNAL` | Native metrics kept separate when required |
| LinkedIn | 6 | `DEFERRED` | Adapter shape reserved |
| OpenAI API | 2+ | Mock-first for LLM calls | Empty key → no live generation claimed |
| Ollama (local) | 2+ | Not wired | SSRF-safe allowlist when enabled |
| Sign in with ChatGPT | 6 | `BLOCKED_EXTERNAL` | Commercial partner access |
| Runway | 4 | Not started | Until budget + keys |
| WhatsApp Cloud API | 5 | Not started | Opt-in recipient ≠ Business sender |
| MinIO / S3 | 1 / 4 | Often `BLOCKED_EXTERNAL` locally | Registry pull may fail |
| FFmpeg worker | 4 | `NOT_STARTED` | Local render |

## How Connections Center behaves

1. Operator opens **Connections**.  
2. Sees the provider catalog (social / intelligence / media / notifications).  
3. Chooses **Connect** → live OAuth/config path.  
4. Without credentials → honest **blocked** response; nothing is marked connected.  
5. **Test connection** runs a measured health ping when a real connection exists.

Implementation: `services/api` connections routers/providers and `apps/web` Connections pages. See [TRACEABILITY.md](./TRACEABILITY.md).

## Enabling a real provider (checklist)

Do this **outside** chat transcripts; never paste secrets into prompts.

1. Create the official developer app with the provider.  
2. Put client id/secret in local `.env` / secret store only.  
3. Confirm redirect URLs match `PUBLIC_WEB_URL`.  
4. Keep `EXTERNAL_WRITES_ENABLED=false` until read path is verified.  
5. Update [STATUS.md](./STATUS.md) only after sandbox proof — then `VERIFIED_SANDBOX`, never jump to `VERIFIED_LIVE` casually.

## Related

- [STATUS.md](./STATUS.md) — blockers  
- [SECURITY.md](./SECURITY.md) — token handling  
- [GETTING_STARTED.md](./GETTING_STARTED.md) — local run  
