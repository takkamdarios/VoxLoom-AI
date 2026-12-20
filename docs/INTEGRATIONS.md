# VoxLoom AI — Integrations

All connectors start as **disconnected**. Status values:  
`disconnected` | `connecting` | `authorized_read_only` | `authorized_write` | `needs_permission` | `expired` | `failed` | `unavailable` | `manual_export`

| Provider | Phase target | Current status | Notes |
|----------|--------------|----------------|-------|
| OpenAI API | 2+ | NOT_STARTED | Mock LLM adapter first |
| Ollama (local) | 2+ | NOT_STARTED | SSRF-safe endpoint allowlist |
| Sign in with ChatGPT | 6 | BLOCKED_EXTERNAL | Requires commercial partner access |
| TikTok OAuth / APIs | 3 | NOT_STARTED | Read-only first; posting gated |
| Meta (IG/FB) | 6 | NOT_STARTED | |
| YouTube | 6 | NOT_STARTED | Native metrics kept separate when required |
| LinkedIn | 6 | DEFERRED | Extensible adapter |
| Runway | 4 | NOT_STARTED | Mock until budget + keys |
| WhatsApp Cloud API | 5 | NOT_STARTED | Opt-in recipient ≠ Business sender |
| Email / in-app | 5 | NOT_STARTED | Fallback channels |
| MinIO / S3 | 1 | IN_PROGRESS | Local media |
| FFmpeg | 4 | NOT_STARTED | Local worker |

Official docs starting points are listed in the master prompt §14. Verify versions before enabling capabilities.
