# Privacy (GDPR / RGPD)

Privacy **by design** for EU/Belgian operators and creators.  
**Guardian** (agent) can assist with drafts; it does **not** certify legal compliance.

## Principles (plain language)

| Principle | Practice |
|-----------|----------|
| Purpose limitation | Document why data is processed; templates need human legal review |
| Minimization | Send the least data necessary into any LLM or connector |
| Isolation | Workspace boundaries in API, DB, jobs, storage, and events |
| Retention | Conservative defaults; shorter of platform vs legal limits |
| Rights | Access, correction, export, deletion, restriction, objection |
| No dark patterns | No follower off-page surveillance; no sensitive-attribute targeting |

## What exists in the product today

| Capability | Notes |
|------------|--------|
| Workspace scoping | All tenant models filtered by `workspace_id` |
| Privacy route | UI scaffolding + processing-register placeholders |
| Role / permission limits | No destructive `delete_*` social actions in default matrix |
| Honest connectors | Mock vs live clearly separated |

## What is **not** claimed

- DPIA completion  
- Signed DPAs  
- Final controller/processor determinations  
- “GDPR certified” marketing language  

Those require **human counsel**. Engineering keeps the doors closed; lawyers write the notices.

## Operator tips

1. Prefer local/mock modes until a DPA and retention schedule exist for your org.  
2. Do not paste personal data of real followers into War Room prompts casually.  
3. When enabling live connectors, review each scope against a written purpose.

## Related

- [SECURITY.md](./SECURITY.md)  
- [PRODUCT_SPEC.md](./PRODUCT_SPEC.md)  
- [INTEGRATIONS.md](./INTEGRATIONS.md)  
