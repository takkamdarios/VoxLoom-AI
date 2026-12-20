# VoxLoom AI — Security

## Threat model (initial)

| Threat | Mitigation |
|--------|------------|
| Prompt injection via comments/uploads | Untrusted content never becomes system instructions; tool allowlists; policy fail-closed |
| Unauthorized publish | Approval binding + separate delivery worker; `EXTERNAL_WRITES_ENABLED=false` by default |
| Tenant leakage | workspace_id filters + tests |
| OAuth forgery / replay | State/PKCE, signature validation (when connectors land) |
| Secret exposure | .env only; secret scanning in CI; no tokens to LLM/frontend |
| Media exploit | MIME/size validation; sandboxed FFmpeg argv (Phase 4) |
| Cost abuse | Budget caps; estimate before spend |

## Baseline controls (Phase 0/1)

- Password hashing (bcrypt/argon2)  
- HTTP-only session cookies  
- CORS allowlist  
- Request IDs  
- Role checks on workspace routes  
- Dependabot + GitHub Actions lint/test  
