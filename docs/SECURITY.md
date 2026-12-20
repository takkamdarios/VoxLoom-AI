# Security

This document is the **engineering security baseline** for VoxLoom AI. It is not a penetration-test report.

## Threat model (initial)

| Threat | What we do |
|--------|------------|
| Prompt injection via comments/uploads | Treat as untrusted data; never promote into system instructions; tool allowlists; fail-closed policy |
| Unauthorized publish | Approval binding (roadmap) + separate delivery worker; `EXTERNAL_WRITES_ENABLED=false` by default |
| Tenant leakage | Every query scoped by `workspace_id`; cross-tenant tests |
| OAuth forgery / replay | State + PKCE + signature checks when live connectors land |
| Secret exposure | `.env` only; CI secret scanning; never send tokens to the LLM or browser |
| Media exploit | MIME/size validation; sandboxed FFmpeg argv (Phase 4) |
| Cost abuse | Budget caps; estimate before spend (when paid providers land) |
| Destructive social actions | **No** `delete_*` permissions in the default matrix |

## Controls that exist today

| Control | Detail |
|---------|--------|
| Password hashing | bcrypt/argon2 via API auth stack |
| Sessions | HttpOnly cookies; secure flag configurable |
| CORS | Allowlist from `CORS_ORIGINS` |
| Request IDs | Correlation for logs |
| RBAC + permissions | Role membership + explicit action checks |
| CapabilityGate | UI hides unfinished / unauthorized surfaces |
| Dependabot + CI | Lint/test on GitHub Actions |

## Secrets handling (operator rules)

1. Copy `.env.example` → `.env`.  
2. Never commit `.env`, provider tokens, or session dumps.  
3. Do not paste secrets into Cursor chats or README screenshots.  
4. Rotate `AUTH_SECRET` before any shared/staging deploy.  
5. Prefer OS/secret-manager storage for live OAuth clients.

## Authz cheat sheet

```text
Authenticated?  → session cookie valid
In workspace?   → membership row exists
Allowed action? → permissions matrix (e.g. publish_post)
External write? → also requires EXTERNAL_WRITES_ENABLED + approvals (when built)
```

`delete_post` and similar destructive actions are **denied** by design in the current matrix.

## Reporting issues

If you find a vulnerability in this repository:

1. Do **not** open a public issue with exploit details.  
2. Contact the maintainers privately.  
3. Include reproduction steps and impact — not a full weaponized PoC against third parties.

## Related

- [PRIVACY.md](./PRIVACY.md)  
- [ARCHITECTURE.md](./ARCHITECTURE.md)  
- [INTEGRATIONS.md](./INTEGRATIONS.md)  
