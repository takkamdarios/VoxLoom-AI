# VoxLoom AI — Production experience, integrations, permissions and release QA
## Follow-up instruction for Cursor Agent

Act as the senior full-stack engineer, product designer, integration engineer, security engineer and QA lead responsible for delivering VoxLoom AI as a coherent, professional product. Work in the existing repository. This instruction supplements the existing Master Prompt and QA & War Room Redesign Prompt; preserve their functional, 35-agent, human-approval, strict review, brand vocabulary, privacy, scheduling and test requirements. Implement changes; do not merely propose mockups or rename placeholders. Do not start a parallel application.

### 1. Audit the current branch before editing

Read the repo, its instructions, current diff, project docs, migrations, tests, and current frontend/backend. Inspect the running application at desktop and mobile sizes. The GitHub snapshot inspected on 20 December 2026 showed the following; recheck because local changes may be newer:
- `apps/web/src/lib/nav.ts` defines five groups, 21 routes and phase metadata; `components/shell/Sidebar.tsx` prints P2/P3/P4/P5/P6 and renders all groups expanded.
- `components/ui/primitives.tsx` and `components/ui/PhasePage.tsx` are the source of PhaseBadge, PhaseState and roadmap placeholder copy. Search all routes, not just the sidebar.
- `app/(app)/overview/page.tsx` shows fixture metrics, counts any status other than disconnected as connected, and has no filter controls.
- `app/(app)/connections/page.tsx` uses generic Unplug icons, a disabled Connect button and Phase 3 badge.
- `services/api/app/routers/metrics.py` hardcodes the connection summary; `main.py` has no dedicated integration router in the inspected snapshot.
- `app/(app)/settings/page.tsx` is read-only and has a member-management placeholder. The auth router has register/login/logout/me, not editable profile operations.
- `components/shell/Header.tsx` includes the notification placeholder. Analytics, approvals, inbox, calendar and notifications are PhasePage shells.
- `components/brand/BeaconLoader.tsx` and SignalBeaconLogo already implement brand geometry and animation: reuse them.
- docs/STATUS.md describes incomplete integrations and external credential/storage blockers. Treat documented test outcomes as claims until rerun.

Use repository conventions, current Next.js/FastAPI/Postgres stack, typed APIs, migrations, design tokens and components. Preserve existing user records and all 35 built-in agents. Never overwrite newer work or reset a populated database. Keep API compatibility where sensible.

### 2. Remove the development experience from the product

Audit every page, sidebar, menu, search result, empty state, alert, modal, tooltip, accessibility label and onboarding step. Remove visible phase numbers, P2/P3/etc., PhaseBadge/PhasePage/PhaseState usages, coming-soon panels, internal progress explanations, TODO text, raw implementation identifiers and irrelevant explanations. Remove generic "Live" badges that imply verification without evidence. Remove obsolete components only once usages/tests have been migrated. Keep roadmaps and honest engineering status in docs, not in the interface.

Replace phase placeholders with working features and genuine data-backed states. Merge overlapping screens when doing so improves usability. If a capability cannot be used due to OAuth approval, missing configuration, account type or platform limitations, show a concise actionable state such as "Connect Instagram to see insights", "Reconnect account", or "This account does not support editing published posts". Do not fake a feature or silently hide a problem. Do not present an unimplemented feature as ready. For nonessential unfinished features, remove the customer-facing entry from navigation, search and tabs until usable; preserve roadmap details and safe legacy-route behavior. Implement essential missing features rather than permanently hiding them. A release must have no dead ends or inert advertised controls.

Use the existing premium dark Signal Beacon brand (emerald diamond, cyan arcs); elegant spacing, purposeful typography, clear action hierarchy, accessible contrast, restrained motion. No decorative filler, fake metrics, placeholder avatars or excessive badges. Keep necessary status, validation, privacy and approval notices.

### 3. Redesign navigation and work tabs

Use a compact vertical accordion, not a long permanently expanded list. Make Dashboard (/overview) a prominent direct link. Proposed information architecture (adapt to actual implemented routes and avoid duplicating destinations):
- AI Workspace: War Room, Agents; Agent Builder only when functional.
- Content: Studio (drafts and media), Calendar, Inbox, Approvals; Quality belongs in approvals/quality detail.
- Insights: Analytics, Trends, Audience, Competitors, Strategy (merge less-used reports as tabs within Insights if beneficial).
- Management: Connections, Automations, Brand & Vocabulary, Permissions, Settings; privacy and audit accessible within Settings.
- Persistent, compact bottom account/settings shortcut if useful; alerts in top header, not another redundant primary link.

Each group header is a real button with section icon and chevron, click opens and click again closes. Closed by default other than the group needed for the current route; opening another group must not force scrolling. Prefer one open group at a time; user can collapse the active group too. Persist explicit group state per signed-in user/workspace. Deep links initially reveal their active route without continually reopening after manual collapse. Accessible keyboard navigation, aria-expanded, active highlighting, smooth height animation respecting reduced motion. Retain the optional narrow icon rail and mobile navigation drawer, with accessible group flyouts or expansion on click; no hover-only functions. Keep the command palette aligned with actual usable routes and permission checks.

Add an application-level workspace tab strip below the top bar. Dashboard is the fallback/home tab. Clicking a navigation item opens or focuses a tab (avoid duplicate keys); tabs can be switched, closed individually, and optionally "Close other tabs." Closing the active tab focuses the most recently active remaining tab; closing the last one returns to Dashboard. Dashboard itself can close when another tab exists. Clearly distinguish tabs from sidebar accordion groups. Persist tab route and layout preferences safely per user/workspace without leaking sensitive content; keep browser Back/Forward, deep links, reload, URL query state and nested routes coherent. Handle unsaved edits with save/discard/stay prompt; do not discard drafts or open network streams unexpectedly. Limit mounted resources and cancel obsolete requests. Mobile: horizontally scrollable tab bar or compact tab switcher. Support keyboard navigation and meaningful close-button labels.

Inside Dashboard, make relevant panels (Connections, Performance, Publishing, Agent activity, Alerts) independently collapsible with persisted preferences. Closing a panel must not cancel any server-side task. Do not introduce duplicate tab strips for no reason.

### 4. Dashboard and statistics that answer real questions

Replace demo-only overview plumbing with real authorized workspace data. Use a single shared typed query and backend filter contract across summary KPIs, chart(s), platform breakdown, content list and exports. Initial default last 30 days, workspace timezone; quick ranges Today, 7/30/90 days and custom dates, compare prior equivalent period toggle. Filters: platform (All or multiselect with brand icons), connected account/channel, content type (post/video/reel/short/story when supported), category/content pillar/campaign, optionally organic vs paid only when reliably provided. Choose only valid filters for selected providers; searchable dropdowns where needed. Reset, active filter chips, URL synchronization, no redundant requests; stable sorting and pagination.

Overview priorities: views/impressions/reach (separate meanings), engagement and audience growth, top content, published/scheduled content, comment/reply workload, approval queue, failed jobs, connection health and agent tasks. Use correctly labeled metrics and formulas: sum interactions from supported fields; rate = supported interactions / compatible denominator times 100; reply rate = distinct answered actionable comments / actionable comments times 100. Do not average incompatible rates or sum unique reach/followers across platforms as if deduplicated. Use clearly labeled provider-specific definitions, currency/timezone and comparison windows. Zero vs missing data vs unavailable metric must be distinguished. If denominator is zero, show not applicable. Show last sync and stale data status, metric source and tooltip definition. Give meaningful date/axis/units and chart legends; show an appropriate empty state with Connect account or Adjust filters action. Do not show seed data in normal workspaces. Include accessible table alternative and responsive layout. Test against manually calculated dataset and compare API/DB/UI/export results, including local-day and DST boundaries.

### 5. Connections: real account lifecycle and brand identity

Create a real persisted, workspace-scoped connector registry and account model; not just a disconnected summary dictionary. Use a reusable brand-icon component with official permitted brand assets and labels. Distinguish:
- Social: TikTok, Instagram, YouTube, plus Facebook, LinkedIn, X and other integrations in the agreed product scope when actually supported and properly configured.
- AI/media: OpenAI API connection, existing authorized generation/editing providers (e.g. Runway), and storage/rendering as relevant.
- Notifications: WhatsApp verified delivery configuration, email and in-app.
- Sign-in with ChatGPT only if an officially available supported integration is configured; do not request ChatGPT passwords/session cookies. ChatGPT subscription and API access/billing are distinct. Verify provider documentation and current terms/scopes before implementation; do not invent APIs.

Use official provider logos (not the same generic plug icon on every card), accessible names and balanced logo sizes. Show provider name, account avatar if available, handle/channel/page display name, account type where meaningful, clear state, granted capabilities, last verified connection, last successful sync, freshness, and concise contextual action. Separate multiple accounts on the same platform. For not-yet-connected providers, use only genuine configuration/connection actions and accurate prerequisites. Never treat "error", "expired", "connecting" or "unconfigured" as connected.

Implement real Connect flow: OAuth with anti-CSRF state, PKCE where supported, server-side token exchange, redirect validation, consent scopes, account/page selection, callback failure/cancel, timeout, health verification and first authorized sync. For API-key providers use secure masked input and provider verification; never log, return or persist plaintext secrets client-side. Encrypt tokens/credentials at rest, enforce tenant and role authorization, refresh when allowed, rate-limit and retry safely, handle expiry/revocation/partial consent/rate limits. Disconnect must revoke/forget access as appropriate, stop or block dependent scheduled writes, and make historical data policy explicit. Do not delete external posts. Separate real provider credentials, authorized sandbox and test adapter modes; no fake "Connected" badge.

Each authorized social account needs a subtle external-link icon button with tooltip "Open Instagram profile" etc. It opens the verified account/page/channel URL in a new tab (noopener/noreferrer), not just the provider homepage; allowlist scheme/domain and validate provider identifiers; use provider-supplied canonical URL or documented safe construction. Never include tokens, phone numbers or secret keys in links. If unavailable, hide action or explain why. For non-social connections, use a clearly named relevant console or manage action only when supported (no misleading Open profile icon on OpenAI or WhatsApp recipient). Display actions in a compact menu: Test connection, Sync now, Permissions, Reconnect, Disconnect when authorized and applicable.

### 6. Ping, connection health and branded loading

On each account card add "Health" / "Test connection" (small activity/heartbeat icon). Show measured application-level authenticated request latency (ms) as Ping, not invented ICMP or a static number. Measure server-side elapsed time using the intended provider capability/identity endpoint; distinguish local network failure, provider timeout, authentication failure, rate limiting, stale result and successful check. Record checked timestamp, latency, status and response category without secret or unnecessary personal data. Show "Not tested" until measured; no green health if credentials expired. Respect limits, debounce parallel clicks, use periodically refreshed health only when sustainable. Keep health check read-only, inexpensive, and distinct from data sync. For notifications, do not send a real test message unless user explicitly authorizes delivery; a connectivity test is not a message-send test.

Reuse the Signal Beacon loader during authorization, callback validation, credential checking and first sync. Animate center diamond pulsing softly and twin cyan arcs transmitting outward. Optional small provider logo with proper spacing. Preferred brand line:
"One connection. Your entire social world in focus."
Operational line: "Connecting to Instagram…" / "Verifying your account…" / "Syncing your insights…" according to actual stage. Full success feedback only after genuine verification; if first sync fails, show connected-but-sync-failed rather than a false complete success. Respect reduced motion, accessibility, focus management, cancel where possible, timeout, retry and progress truthfulness. No forced wait or fake percent. Use a small inline variant for background health checks, not a fullscreen overlay for routine refresh.

### 7. User profile and workspace settings

Add My Profile reachable from avatar menu (distinct from brand profile). Editable name, avatar, locale/language, personal timezone and notification preferences. Show email and implement secure email change with verification, current-password/re-authentication and uniqueness check; implement password change with old-password verification, optional session revocation and secure reset path as supported. Profile edits validate and persist server-side. Avatar upload: validated restricted MIME/size, safe storage, protected access where needed, initials fallback. Update the header immediately after successful mutation, not via a forced logout. Handle loading, success, failure, unsaved edits and retries. Account preferences are per user; workspace name, timezone, brand, member role/configuration are distinct and only manageable by authorized roles. Add member invitations/role editing if promised and safe; never allow privilege escalation or removing the last owner. Show actionable session/security information; do not expose internal IDs in normal screens. Preserve privacy/export and authorized data-rights workflows.

### 8. Permissions — influencer controls every social action

Create a dedicated Permissions page and per-account shortcut in Connections. Make it clear these are VoxLoom's delegations to agents, not a way of granting provider scopes. Select platform + particular account (or workspace default template), and show grouped accessible checkboxes with descriptions. Owner/authorized manager can edit, save, reset defaults and inspect effective permissions; read-only members cannot change them. Proposed permissions:

| Group | Action keys / user-facing controls |
|---|---|
| Read & monitor | Read posts, read comments, read messages where supported, view analytics, access account details |
| Content | Create drafts, create posts, edit drafts, edit published posts where supported, schedule posts, publish approved posts |
| Community | Create comments, edit own comments where supported, reply to comments, draft replies, respond to messages where supported |
| Media & insights | Generate/edit media via authorized provider, sync insights, create reports |

All supported non-destructive action preferences are selected by default as requested; show them for preview during onboarding before owner confirmation. Only execute when the user has accepted authorization, the provider grants the necessary scopes, the account/action is supported, the local policy permits it, the actor/agent has the required role/tool, and the approval/safety/consent gates pass. Unavailable or missing-scope actions are clearly marked, not enabled by a decorative checkbox. Reconnection or new scope consent must occur through official provider flow. Do not request unnecessary access; for expansion ask for informed explicit authorization. Default checked must never itself mean permission to publish automatically or incur cost. Keep existing external-write kill switch and approval-by-content-hash, strict Judge review, Lexis language rules and GDPR Guardian. Review and approval required before external writes according to policy; scheduled jobs must reference authorized, approved artifact versions. No silent bypass for human, agent, admin, scheduler, CLI, adapter or direct API caller.

**No external social content deletion feature.** No Delete post, Delete comment or Delete message action, permission option, tool, agent instruction, automation or direct connector route. Do not request delete-specific OAuth scopes; if a platform bundles capabilities, still enforce a positive allowlist of individual actions at tool/API/adapter level. Reject deletion attempts with auditable denial. Do not confuse this with disconnect, canceling scheduled jobs, security revocation, retention/QA cleanup, or legitimate privacy/data erasure requests within VoxLoom. Preserve those protected data-rights and operational workflows.

Persist preferences by workspace/account/action, record who changed them/time/version and audit old/new values. Effective authorization = role AND agent tool scope AND owner-confirmed local action preference AND provider capability/grant AND current account health/auth validity AND safety/approval gates. Check again at execution, including after schedules/queued tasks or permission revocation. No cross-tenant access or optimistic state claiming saved when API failed. Disabling an action must block pending/deferred execution of that action; warn about affected schedules. Include automated negative tests against both user and agent/API/job bypass attempts. If two admins edit concurrently, protect against lost updates.

### 9. Actionable alerts and notifications

Turn the existing bell into a real alert center with unread count, recent items, mark read/unread, acknowledge, view all and filter by category/severity/status/account/date. Show current critical issues on the Dashboard. Use direct links to relevant objects (connection, post, calendar job, review, War Room task, privacy incident). Keep rich audit logs distinct from notification feeds; read/acknowledge does not delete audit evidence.

Event categories:
- Connections: account connected/revoked/expired, repeated health check failures, sync overdue/failed, missing required scopes.
- Publishing: upcoming scheduled item (configurable reminder), approval needed, rejected/revision required, blocked or failed publishing, successful publishing receipt.
- Community: actionable mentions or comment backlog, important response pending; use transparent rules rather than fabricated sentiment conclusions.
- Agents & quality: task failed, supervisor escalation, strict review failed repeatedly, vocabulary/brand violation, budget/timeout.
- Privacy & security: suspected policy violation, unusual access/permission change, unauthorized attempt (minimize personal information).
- Performance: configurable drop/spike threshold with sufficient real observations, meaningful prior comparison window, deduplication and cooldown.

Persist alerts with severity, category, workspace, target, actionable text, creation time, read/ack metadata and fingerprint. Implement idempotent event fanout, deduplication, user-specific preferences, optional email/WhatsApp notifications with verified recipient and explicit opt-in, quiet hours/timezone, retry/backoff, delivery audit, no secret or sensitive data in outbound notices. Do not announce successful delivery without provider evidence. Handle disconnected providers without notification storms. No sample alerts after QA cleanup.

### 10. QA and release verification

Apply the prior QA and War Room redesign test plan as well. Use deterministic synthetic fixtures only in a dedicated isolated QA environment. Don't seed real accounts, use real personal data, send real messages, publish external posts or incur paid model/API calls without explicit separate authorization. A mock proves the application contract, not production-provider connectivity. For each provider distinguish verified sandbox, verified live, blocked by credentials/app review and unsupported capability in engineering evidence, never claim unsupported live checks passed.

Run automated unit/API/integration/browser tests and manual responsive/a11y verification. At minimum add these regression cases (expand with boundary/concurrency/error scenarios):
- UI01: Every visible route, tab and menu; no phase/roadmap/coming-soon development copy, obsolete links or inactive controls.
- UI02–05: Accordion open/close/reload/deep link, active group manual collapse, mobile and icon rail, keyboard, reduced motion.
- UI06–10: Tab dedup, focus, closing active/last tab, Back/Forward, workspace isolation, unsaved form, reload, collapsed dashboard panels.
- CON01–06: Logo/label/account display; OAuth success, denial/cancel, callback replay/invalid state, timeout, account selection and multiple accounts.
- CON07–12: Expiry/refresh/revocation, missing scope, rate limit, health timing, ping failure and stale result, sync failure vs health, concurrent connect, disconnect and blocked job.
- CON13–15: Verified external profile deep link, no secret or malicious URL, inaccessible account, provider capability differences and unconfigured credentials; fake connected badge forbidden.
- LOAD01–03: Genuine loader stage, slow/retry/cancel/timeout, reduced motion and focus.
- STAT01–08: Platform/account/date/type/category filtering; custom/reversed/missing range; timezone/DST; exact aggregates, comparison period, no data, zero/missing denominator; unavailable metric; exports same filtered results; rapid filter switching.
- PRF01–06: Name/avatar/language/timezone updates, validation and upload limits, persistence/header refresh, email verification, password security, unsaved changes; cross-tenant/member role/last-owner protection.
- PERM01–10: Default non-delete selections; missing-scope/unsupported actions; persistence; disable/re-enable; role/agent restrictions; recheck queued actions; approval/hash/Guardian/Judge blocks; delete attempt blocked at all layers; concurrent changes; audit.
- ALERT01–08: Real event generation, unread count per user, deep link/access control, read/acknowledge, deduplication/cooldown, settings, quiet hours and timezone, retry/failure, disconnect, no fake external delivery.
- SEC01–06: Secret redaction/encryption, CSRF, tenant isolation, RBAC, XSS/open redirects, rate limits and authorization bypass.
- CLEAN01–05: Seed idempotency, scoped cleanup dry run, cleanup actual QA fixtures only, zero runtime seed data in clean normal workspaces, built-in agent registry and existing user records untouched; test rerunnable.

For UI evidence capture current screenshots before and after at 1440px, 1024px and narrow mobile; verify labels, focus, keyboard, scrolling, no clipping and no console errors. Run actual lint, typecheck, unit/integration suites, migration upgrade with existing test data, production build and Playwright flows; record exact commands, outputs and counts. Use real local DB/queue where possible plus provider mock contracts and an opt-in sandbox/live smoke only with credentials/approval available. Do not fake green CI or delete failing tests to pass. Fix defects, rerun impacted tests and the regression suite. Review errors, security and accessibility. Run scoped fixture cleanup at end, retain fixtures and test code (not seeded production/runtime rows); verify cold start with real empty user workspace and preserved 35 definitions. Do not expose demo credentials or secrets.

### 11. Deliverables and stop criteria

Implement working code, tests, migrations, typed endpoints, updated provider capability documentation and concise user-facing text. Update docs/STATUS.md, docs/TRACEABILITY.md, docs/QA_TEST_MATRIX.md, docs/QA_FINDINGS.md and docs/QA_EVIDENCE.md (reuse existing files/format); add cleanup proof in docs/QA_CLEANUP.md. Include feature-by-feature evidence and explicit external blockers. Report changed files, UI before/after, actual test results, deletion-denial checks, seed cleanup counts, retained data and precise next actions for external provider permissions. Do not commit credentials or raw screenshots containing private information. Do not claim production ready unless essential workflows pass their relevant end-to-end gates; an unverified external integration is not fully live even if the app builds. The desired final result is a clean influencer-facing VoxLoom AI app, not an engineering roadmap on screen.
