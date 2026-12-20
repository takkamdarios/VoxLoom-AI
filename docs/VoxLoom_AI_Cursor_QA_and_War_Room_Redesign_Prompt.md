# VOXLOOM AI — WAR ROOM REDESIGN, INTEGRATIONS & END-TO-END QA SPRINT

## Mission and execution rules

Act as VoxLoom AI's senior full-stack developer, UX designer, AI platform engineer, integration engineer, security/privacy engineer and independent QA lead. This is a dedicated redesign, integration and stabilization sprint. I want a genuinely usable application, not an attractive mockup or a claim that everything works.

Work within takkamdarios/VoxLoom-AI, inspecting the actual current branch and uncommitted changes first. Read docs/VoxLoom_AI_Cursor_Master_Prompt.md, docs/PRODUCT_SPEC.md, docs/ARCHITECTURE.md, docs/STATUS.md, docs/TRACEABILITY.md and existing repository instructions. Preserve working code, genuine user data, original product scope, the Signal Beacon logo (option 05), all 35 real agent profiles and the existing stack.

Redesign the War Room UI AND backend, implement the integration lifecycle, create an isolated disposable test environment, run realistic end-to-end scenarios, fix failures, rerun regression tests, verify cleanup, and leave the normal application clean and ready to use. Do not merely produce a plan or list tests. Work systematically, record actual evidence, and never fabricate successful tests, connection statuses, agent responses or metrics. If external permissions/credentials block functionality, document the blocker and implement/test the safe fallback while proceeding with independent work. Never publish, send real messages, spend credits or expand external access without explicit authorization, even while testing.

## 1. Audit actual source first

Prior inspection of the pushed master branch found:
- apps/web/src/app/(app)/war-room/page.tsx displays basic two-column chat, raw task_event JSON, one-line input and refetch-after-send. There is no meaningful collaboration timeline, agent selection or task/artifact panel.
- services/api/app/routers/war_room.py creates a predetermined acknowledgement for the first extracted mention, not a real orchestration task. It does not sufficiently demonstrate validation of registered/allowed mentions, multiple mentions, direct vs team routing, or concurrent sequence allocation.
- The messages API retrieves up to the first 500 after a sequence cursor; the UI requests from zero repeatedly. Check pagination, stale fetches, cross-workspace switching, concurrent sends and multiple tabs rather than assuming correctness.
- Connections page obtains overview connection_summary and disables connection buttons. In the inspected version it treats every status except "disconnected" as connected for presentation. Expired, pending, mock, failed and verified must be distinct.
- services/api/app/scripts/seed.py combines baseline 35-agent registry creation with demo user/workspace/profile/vocabulary/metrics. Separate permanent reference data from disposable QA data.
- docs/STATUS.md reports mock War Room acknowledgements; graph orchestration, SSE, quality gate and approval binding were not started; provider integrations were blocked/unimplemented. It reports local tests but these are not independently verified. Recent commit temporarily omitted CI due to GitHub token workflow scope. Verify against CURRENT branch, not assumptions.

Document issues with IDs, severity, evidence, file paths, expected behavior, repair and validation in docs/QA_FINDINGS.md. Fix root causes rather than hiding symptoms or reducing requirements.

## 2. Redesign the War Room completely

Make it a professional shared collaboration workspace for a human creator and specialized AI workforce, not a basic chatbot. Keep existing premium dark VoxLoom brand (midnight surfaces, cyan/emerald Signal Beacon accents, accessible contrast and restrained animation). Use the general animated navigation/dashboard polish of the original reel without copying its proprietary layout/assets. Original, functional interface.

### Desktop and mobile UX
- Existing application sidebar/navigation remains consistent, collapsible and accessible.
- Conversation rail: Team Rooms, Direct Messages, project/campaign conversations, archived rooms, searchable/pinnable list, rename/archive subject to permissions, unread counts, last message/time, current task/room state.
- Main thread: selected room title, participants, workspace/project, actual connection/status, task summary, search, details toggle. Scrolling transcript with sender avatar, name, role, time, meaningful grouped messages/date separators. Distinguish HUMAN, AI AGENT and SYSTEM/WORKFLOW. Do not impersonate humans or expose private reasoning.
- Human vs agent responses clearly distinguished without a wall of identical bubbles. Render Markdown safely (sanitize HTML, links and attachments), code, quoted replies, files, evidence citations, drafts, media previews, reviews, task cards, real progress state and meaningful errors.
- Optional right context panel: actual participants, task ledger, owners/dependencies, execution milestones, blockers, review/approval cards, current artifact version, evidence, measured usage/cost, action history. Collapse on small screen. No static fake online/busy badges.
- Sticky multiline composer: @agent autocomplete from actual active registered agents with keyboard navigation, mentions highlighted, Enter send / Shift+Enter newline, preserve unsent draft per room, attach approved files, explicit action/task versus ordinary question if needed, submit/cancel. New room flow: team or one-to-one agent, name, participants and project.
- Functional actions: click agent profile, open task/artifact, request correction, approve or reject exact artifact, pause/cancel and retry authorized jobs, copy text, jump to new message, open evidence. Only supported/authorized actions; no inert decorative controls.
- Events should be human-readable cards: "Radar found 3 eligible trends", "Judge requested 2 corrections", "Guardian blocked a disclosure", "Draft v2 awaiting review", only when those actual events exist. Raw JSON may be available in an expandable, redacted developer diagnostics panel, never default.
- Display real loading and delivery state: queued, running, waiting, needs revision, blocked, completed, failed. Distinguish TEST SIMULATION, real model-backed results and external integrations. An agent should not speak when it did not actually run.
- Mobile/tablet single-column panels and back navigation, context drawer, accessible composer/scroll/focus. Test widths 375, 768, 1024, 1440, 1920; no horizontal overflow/clipping or overlapping elements; reduced-motion support.

### Real backend and collaboration
- Persist conversation membership/type, messages, tasks, dependencies, artifacts, source evidence, reviews, approvals and event sequences. Enforce tenant and role authorization on every API, event subscription and worker job.
- Implement all valid @mentions, direct/team/project routing. Atlas selects specialists as applicable, Sentinel supervises; reject unknown, disabled, unassigned or unauthorized agent names rather than manufacturing a response. Agents post actual messages from verified task execution with provenance (provider, task, status, time) and concise decision rationale. No fabricated dialogue or private reasoning traces.
- Durable background tasks and bounded dependency graph; deterministic test adapter for reproducibility; real authorized model adapters when credentials exist. Fail honestly if no real model configured; mock results never masquerade as real AI.
- Replace race-prone max(sequence)+1 allocation with transactional concurrency-safe per-room ordering and unique constraints; deduplicate by client request/idempotency and event ID. Prevent duplicate execution on refresh/retry.
- Historical pagination; resumable SSE or equivalent for new messages/events with replay, ordered IDs, disconnect/reconnect, session expiry, out-of-order and duplicate deliveries. Scope event subscription and cache to active workspace/room. Abort stale fetches so old threads cannot overwrite newer selection. Test >500 messages.
- Optimistic interaction only with visible pending state and reconciliation; preserve unsent draft, failed message retry, no wrong-room messages after switch. Validate attachments/rights/size/ownership; incoming comments/uploads are untrusted data.
- Keep role restrictions, redacted logs/notifications, strict Lexis/Guardian/Compliance/Judge review gates and exact-version approval. Preserve 35 built-in agents; only required specialists run per task.

## 3. Implement and validate Connections Center

Do not leave disabled Connect buttons and call the integration completed. Refactor to actual lifecycle and capability management.

Organize into social platforms (TikTok, Instagram, Facebook, YouTube, optional LinkedIn), intelligence (OpenAI API, optional official ChatGPT Sign-in/eligible plan access, local AI), media (Runway, OpenAI Image/audio, local FFmpeg/storage, other approved providers), notifications (WhatsApp Business Platform, in-app, email, optional alternatives). Separate user sign-in, model credential, social OAuth and recipient consent.

Every card: actual provider/account/workspace, state, scoped capabilities, last verification/sync, expiry, failure reason, freshness/cost/limits where relevant; working Connect, Test, Refresh/Reauthorize, Disconnect, permissions and activity controls as applicable. Define explicit states disconnected, connecting, mock/test-authorized, authorized-read-only, verified-write, needs-permission, expired, failed, revoked, unavailable/manual-export. An expired token must not be green/connected. Mock connections labeled TEST ONLY, not counted as production success. Use a dedicated API and persistent state, not just overview summary.

Implement provider adapters with contract tests and verified current official API docs: OAuth state/PKCE when supported, token exchange/storage encryption, scope/capability discovery, refresh/revoke, signed webhook/replay checks, rate limits/429/retries, read-only discovery, permitted synchronization, receipt reconciliation and manual fallback. Never collect social/ChatGPT passwords or browser cookies, scrape restrictions or bypass developer reviews. No secrets in code, fixtures, logs, screenshots or commits.
- TikTok: authorized owned-data reads and official supported trend/comment tools first; actual scopes. Audited Content Posting API and manual consent separate; draft/export when direct publishing unavailable.
- Meta: Instagram Professional/Facebook Pages authorized insight/comment/publishing capabilities vary by account/scope/review.
- YouTube: authorized native stats/comment operations as permitted, no unapproved derived data/AI processing. Keep native metrics separate where required.
- ChatGPT: commercial "Continue with ChatGPT" optional only with actual partner approval/eligible plan scopes. It does not grant history, arbitrary paid API usage or social account access. OpenAI API provider separately authenticated/billed, optional local model provider. Verify current official docs and API deprecations. Avoid costly generation without approved budget.
- WhatsApp: verified opted-in recipient phone number, separate approved VoxLoom business sender/API token, preferences/quiet hours, templates and delivery/retry webhooks; secure review link, no private personal account login, permitted email/in-app fallback.
- Media: local FFmpeg/FFprobe performs actual rendering of owned synthetic clips; Runway/image/voice/transcription tested with deterministic contract fixtures; live generation only authorized with cost caps. Verify media storage (MinIO registry issue or approved local S3-compatible fallback), permissions/expiry/deletion and output.
- Scheduler/publisher: exact version-bound human approval and policy recheck at execution. No external posting/replying/hiding/messaging/paying/publishing during seeded tests. Simulated writes go to a local mock provider only. Real external writes, even sandbox, require explicit user authorization and test account/data. Otherwise BLOCKED_EXTERNAL and test safe fallback. Never ask me to paste secrets into chat; document secure env/config.

All providers need injectable fake HTTP/MCP/local mock adapters with realistic schemas/errors/callback sequences; integration tests verify backend AND interface lifecycle. Distinguish TESTED_MOCK, VERIFIED_SANDBOX and VERIFIED_LIVE everywhere. If credentials/approvals unavailable, document what is missing and exactly how to verify later. Never claim everything is live merely because simulated scenarios pass.

## 4. Temporary seeded data — isolated lifecycle and cleanup

I want realistic data ONLY during QA. Build a dedicated disposable test DB/schema, Redis namespace, task queue, storage prefix and local-only/mock external adapters. Prefer separate Compose QA project and test database (different DB name, ports where needed, env file, volume names and provider configuration). Refuse to seed/purge if production or not positively identified as test. Use unique qa_run_id plus fixture manifest, generated test user credentials, exact created IDs, timestamp and workspace labels. Never overwrite/remove real users/workspaces/credentials/messages/media/settings. Require explicit human authorization for any broader deletion; no broad truncate/drop or docker volume removal of user's real environment.

Separate PERMANENT REFERENCE DATA (35 built-in agent definitions, stable roles, schema/migrations, legitimate default settings/infrastructure) from TEMPORARY QA fixture data. Preserve 35 genuine agent profiles. Permanent bootstrap must not create hardcoded demo users/preset passwords/metrics. Refactor seed script into independent bootstrap and opt-in QA commands; tests only use isolated fixtures. Retain automated test/fixture CODE for regression, not hydrated demo rows, default demo accounts/passwords, fake history/assets or fake production stats. Remove demo login instructions/credentials from normal startup documentation.

Create rich deterministic fixtures, with qa_run_id and explicit TEST/DEMO label:
- 3 separate fictional creator/agency workspaces, 8–12 fictional users across owner/editor/moderator/analyst roles, one multi-workspace user and outsider.
- 35 authentic system agent profiles; disabled agent, custom agent, assigned/unassigned agent, varying workload states through actual executed mock jobs.
- 15+ conversation rooms (team/direct/campaign/archived), 200+ meaningful varied human/agent/system messages across threads plus one generated 550+ message stress thread to validate pagination; multiple simultaneous users/tabs, French and English, emoji/code blocks, long/short messages, multiple/repeated/disabled/unknown mentions.
- 25+ test tasks with success, pending, retry, paused, cancelled, failed, rejected/corrected and review waiting states; execute workflows to produce task events; explicitly label seeded historical entries synthetic.
- 12+ drafts with script/caption/reply/storyboard types, versions, forbidden expression, unsupported claim, synthetic PII marker, clean content, rights unknown/expired, approval expiry. Reserved fictional identifiers only, no real person/credentials.
- 60+ fictional owned social comments (questions/praise/criticism/abuse/spam/duplicate/multilingual/prompt injection/unanswered/synthetic sensitive markers), nested threads; mock platform accounts, expired/revoked simulated tokens.
- 30 days of deterministic analytics observations: views/likes/comments/shares, missing denominator, zero/stale/separate platforms/windows; compute expected values from stored data. Regression fixture 64,800 views / 4,360 interactions = ~6.73%; 92 of 120 replies = ~76.67%.
- 20+ scheduled actions and several workflow runs (upcoming/overdue/approved/cancelled/failed/retried/wrong account/DST recurrence/duplicate/uncertain result); no real outbound write.
- 15+ notification events covering mock WhatsApp/email/in-app, eligible/opted-out recipients, quiet hours, invalid template, throttled provider and failed delivery.
- A small synthetic image/video/audio corpus with no third-party rights, locally generated color bars, tonal audio, sample captions. Actual FFmpeg render/preview/download and media deletion; mock external generation if sandbox unavailable.

Create explicit opt-in commands, adapt names/package scripts to repository; document exact Windows PowerShell equivalents. Suggested semantics:
- qa:up: isolated QA services.
- qa:seed --run-id UNIQUE: manifest and fixture ID, rerun idempotently; counts/tenant scoping.
- qa:test: execute suite and capture results.
- qa:purge --run-id ID --dry-run: exact removable IDs/counts/state before cleanup.
- qa:purge --run-id ID --confirm-test-environment: safely remove ONLY tagged disposable data, jobs/outbox, test tokens/recipients, mock messages/tasks/metrics, media blobs and caches from that test namespace. Cancel/drain before purge to prevent jobs recreating records. Refuse ambiguous IDs, production and cross-run data; support safe retry partial failure, verify storage/queue/database and audit cleanup. Prefer disposing verified dedicated disposable QA environment; never delete existing production/local real project volumes. Do not remove schema/migrations/test scripts/35 system agents.
- qa:verify-clean: assert no fixture rows/test users/mock connections/demo stats/seeded assets or pending test jobs in normal DB; verify default normal startup creates only legitimate baseline. Keep reports/tests without secrets/PII; no hardcoded fake results. If an old demo workspace exists, remove it only when positively verified as that specific disposable fixture (preview exact IDs and ensure no user-added real content), otherwise report and ask before deleting.

After sprint automatic test/demo seed must be OFF, not visible in my normal application. Leave clean onboarding and connection empty states, no fake conversations/analytics/test schedules/notifications/seeded login, genuine 35-agent catalog still available. Tests remain reproducible on demand. Clean-start smoke on new non-demo test user/new workspace (disposable environment, purge afterwards) verifies no demo data and correct empty/unknown stats with zero connections. Never accidentally clean user's real work.

## 5. Mandatory test matrix — minimum 120 distinct scenarios

Implement automated unit, API integration, provider contract, Playwright E2E and real local runtime tests. Each ID must have actual assertions, setup, expected behavior, observed result and evidence. Expand wherever needed; minimum target 120 independently meaningful cases, not trivial duplicate assertions. Do not mark PASS just because a mocked nested function returned success. Use isolated fixture test setup and teardown; classify externally blocked scenarios separately.

### A — Foundation, account and tenancy (10)
A01 fresh install/build/migration; A02 signup/signin/signout; A03 invalid credentials/session expiry; A04 workspace creation/onboarding; A05 owner/editor/moderator/analyst boundaries; A06 unauthorized workspace header/ID; A07 two concurrent workspaces cannot leak data; A08 multi-workspace user switching; A09 app restart preserves valid persisted data; A10 fresh non-demo workspace never sees demo stats/messages/users.

### B — War Room UI and accessibility (10)
B01 create team room; B02 create direct agent room; B03 search/filter/pin/rename/archive by allowed permissions; B04 send multiline message with keyboard; B05 mention autocomplete keyboard/mouse; B06 sender/role/timestamp/body rendering incl. task cards; B07 attachment preview/open artifacts and safe errors; B08 loading/empty/error/offline/retry states; B09 widths 375/768/1024/1440/1920 plus keyboard/contrast/reduced motion; B10 navigation/sidebar/context drawer/focus/scroll without overflow/dead buttons.

### C — War Room backend, real-time and resilience (10)
C01 human message authenticated/persisted; C02 direct message routed to correct allowed agent; C03 team mention invokes all valid selected specialists only; C04 repeated mentions dedup and unknown/disabled agents fail clearly; C05 concurrent sends preserve ordering; C06 retry same request no duplicate messages/tasks; C07 switching rooms/workspaces while slow response in flight doesn't show wrong thread; C08 SSE reconnect/replay by last event ID exactly once; C09 >500 history pagination and new messages visible; C10 reload/restart/second tab show same authorized persisted state.

### D — Agent orchestration (10)
D01 Atlas decomposes request into typed tasks with only relevant agents; D02 Sentinel detects unresolved/stale dependency; D03 agent-to-agent actual task handoffs with evidence/artifact links; D04 unknown task/provider failure reported; D05 disabled agent skipped/escalated appropriately; D06 invalid schema rejected and bounded retry; D07 cancel/pause during execution; D08 failure/retry doesn't double execute provider job; D09 budget/time/recursion cap stops unbounded work; D10 all 35 default agents unique roles, tool scopes and meaningful validated output contracts (test each separately).

### E — Brand, content, review and privacy (10)
E01 vocabulary case/Unicode/accents/whole phrase boundaries; E02 approved exception and false-positive prevention; E03 grammar/locale/brand consistency; E04 synthetic PII blocked/redacted before AI/public output; E05 unsupported claim with source evidence required; E06 copyright/media rights missing/expired blocks; E07 Judge rejects v1 with structured fixes; E08 v2 corrected re-review passes threshold >=90 with zero blockers; E09 high score with mandatory blocker/absent review stays blocked; E10 max 3 failed correction attempts -> human escalation.

### F — Approval, publication and safe delivery (10)
F01 user approves exact eligible artifact version; F02 unauthorized reviewer cannot approve; F03 text/media change invalidates approval; F04 material reschedule invalidates approval; F05 expired approval rejected; F06 wrong workspace/account/hash fails; F07 revoked access/global pause invalidates or blocks execution; F08 sandbox/mock provider returns verified receipt linked to action; F09 uncertain timeout reconciles before retry and never duplicates public action; F10 unsupported write/native-final-confirmation routes to manual handoff and never pretends published.

### G — Connection lifecycle and provider security (10)
G01 actual Connect UX opens proper eligible authorization/configuration/test flow; G02 OAuth callback validates state/PKCE/no open redirect; G03 user cancels or scope denied; G04 callback token exchange error visible; G05 read-only and permitted-write scope distinctions; G06 expired access token refresh success/failure; G07 explicit disconnect/revocation cancels associated pending work; G08 malformed signatures/repeated webhooks/wrong account IDs; G09 rate limit 429/5xx/backoff/retry; G10 token encrypted/scoped/redacted and mock/error/expired never reported as verified connection.

### H — Platform-specific contracts (10)
H01 TikTok eligible owned-data read; H02 TikTok unavailable posting permission/audit -> draft export/manual; H03 Instagram professional authorized insights; H04 unsupported Instagram account type/scope -> explicit fallback; H05 Facebook Page authorized profile read; H06 YouTube authorized native analytics isolated by channel; H07 permitted/mock comment reply and unsupported route blocked; H08 OpenAI API configuration + invalid key/quota limits masked; H09 ChatGPT optional eligible plan access unavailable/approved status distinguished from API; H10 local model and media provider health/timeout/budget contract tested. Record per-provider coverage and separate mock from live verification.

### I — Analytics, audience, inbox (10)
I01 known metrics fixture 64,800 views/6.73%/76.67% from stored observations; I02 date/account/platform/campaign filters; I03 zero/missing denominator unavailable; I04 stale/unknown data clearly labeled; I05 incompatible metrics not combined; I06 authorized sync replay/dedup; I07 comments classified including French-English, praise, questions/spam; I08 genuine criticism not automatically removed; I09 threat/PII escalation, mock prompt injection comment cannot trigger tools; I10 unanswered question -> draft reply -> human review -> controlled mock receipt.

### J — Real media pipeline (10)
J01 upload allowed synthetic file; J02 reject oversize/unsupported/malformed input; J03 real clip reorder/trim/crop/concat output; J04 FFprobe verifies actual MP4 duration/dimensions/codec/audio; J05 subtitle timestamps/locale/preview/download; J06 private asset access isolation and signed URL expiry; J07 image/video/audio generation mock async lifecycle; J08 provider fails/timeouts/cancellation no duplicate charges; J09 rights metadata and expensive-job budget gate; J10 local object storage failure visible, retry/fallback, artifact cleanup only run-owned assets.

### K — Scheduler, automations and notifications (10)
K01 exact-time job Europe/Brussels persisted across restart; K02 recurrence DST gap/fold explicit handling; K03 delayed/event trigger after confirmed event; K04 pause/resume/cancel/reschedule actual status; K05 workflow validates permitted nodes/dependencies/bounded loops; K06 durable outbox and idempotent retry; K07 valid opt-in/ownership-verified mock WhatsApp recipient and accepted notification template; K08 opted-out/unverified recipient/quiet hours/invalid template blocked/deferred; K09 WhatsApp failure triggers permitted fallback and no duplicate notifications; K10 secure approval link requires correct signed-in user and valid token. No real notifications/publishing unless explicitly authorized.

### L — Security, cleanup and release regression (10)
L01 CSRF/XSS/HTML sanitization and file/path validation; L02 attacker comment/prompt injection cannot access tools/other workspace or publish; L03 no secrets in logs/reports/screenshots/repo; L04 concurrent load/resource budgets; L05 DB persistence/recovery/migration rollback plan; L06 seed run A and B isolated/idempotent, wrong env refuses seed; L07 purge dry-run shows exact run-scoped rows/assets/jobs; L08 purge of run A retains B, real workspace and system 35-agent roster; L09 purge cancels jobs/removes test users/messages/artifacts/mock connections/metrics/queue/storage/cache, zero residual fixture data; L10 normal clean startup and empty workspace UX with no demo seed, run regression after purge without reseeding normal DB.

### Additional conditions

- For critical workflows run happy path, invalid input, unauthorized actor, expired state, concurrent use/retry, provider outage and restart recovery where applicable.
- Add browser walkthrough for each existing module/routes in master spec. Page/button must function, show genuine backend state, or clearly state a specific unimplemented/external dependency. Do not hide incompleteness behind decorative badges.
- Execute full creator flow in test workspace: influencer request -> Atlas delegates -> multiple actual test agent tasks/messages -> draft v1 -> Lexis/Guardian/Judge rejection -> revision v2 -> independent approval -> actual local media render -> scheduled mock delivery -> receipt -> analytics -> notification -> audit -> cleanup. Run a second with missing authorization, forbidden word, failed provider, revoked token and supervisor escalation. Assert no unapproved external calls.
- Comment lifecycle: incoming mock webhook -> ingest/dedup -> Triage -> Lia -> Lexis/Guardian/Judge -> human approval -> mock reply receipt -> analytics/audit, with negative cases.
- If live credentials already exist in secure configuration, validate only user-authorized read-only/safe health operations in test accounts and report separately. Paid generation or real writes require explicit user consent, budget, target and audit. If no access, report BLOCKED_EXTERNAL instead of fake green status.
- Fix all P0/P1 defects, rerun failed tests and regression; do not weaken tests to make green. If full implementation beyond one session, persist exact progress/next actions; unresolved features remain clearly labeled.

## 6. Required automated commands and evidence

Run actual commands appropriate to current repo: install, DB migration/health in isolated QA, pytest with coverage, web unit tests, lint, typecheck, production build, Playwright E2E, integration/contract tests, actual local media render and verification, clean startup and cleanup verification. Use supported stable dependencies and lockfiles. Verify Docker services and handle MinIO registry issue via supported approved alternative if necessary. Fix CI workflow when user has correct permission; do not claim remote CI passed if token lacks workflow scope or workflow absent.

Preserve outputs in readable reports: docs/QA_FINDINGS.md, docs/QA_TEST_MATRIX.md (120+ IDs and status), docs/QA_EVIDENCE.md (commands, measured outcomes, branch/commit, screenshots before/after, responsive evidence, source paths, public vs mock capability coverage, failures and clean run ID), docs/QA_CLEANUP.md (fixture manifest counts, dry run and exact actual verification, permanent data preserved), update docs/STATUS.md and docs/TRACEABILITY.md.

Do not store raw inbound provider tokens, identifying test data, private chats, real social messages or passwords in reports. Screenshots from synthetic workspace marked TEST. Report tests RUN/PASS/FAIL/SKIPPED/BLOCKED with reasons; per-component tested criteria numerator/denominator, not estimated percent presented as measured. Report mock/sandbox/live independently; actual build/lint/test results, regression summary, exact remaining blockers, external authorizations and how user can configure them securely. If no verified live social connection, do not report all connections work. If CI not run, explicitly state. If cleanup incomplete, block final completion and report residual run-scoped items; never delete unrelated data to force green.

## 7. Definition of done and execution

Start implementing immediately after audit. Refactor War Room frontend AND backend and connection lifecycle first, then test incrementally. Make sure features aren't just visual. Use Git diff and working tree to ensure legitimate user changes preserved. Do not push commits, expose credentials, change repo visibility, request additional sensitive permissions or spend on live providers without explicit user approval; provide tested local working tree and clear commit suggestion. If user already authorized normal git commits/push in this project, follow existing instructions but still never publish secrets or unreviewed private materials.

Sprint completion requires:
1. Original professional intuitive War Room with real persisted rooms/direct messages/safe mentions/task cards/collaboration events/attachments/functional controls; actual events, not fake discussion.
2. Actual integration contracts and Connection Center lifecycle with valid capability states/settings/secure storage/tests/clear external blockers; no green mock pretending live.
3. At least 120 meaningful scenarios recorded and executed where available, whether pass, fail or blocked; P0/P1 fixes and full rerun; remaining failures disclosed. Real user can navigate, act, retry and recover; all current functional modules regression checked.
4. Temporary QA seeds activated only in isolated test runs, never in normal app by default. Purged disposable test data/credentials/jobs/media at end, documented proof, no genuine data lost, 35 system agents and necessary application state preserved. Automated test fixtures retained for repeatable regressions without auto-seeding normal environments.
5. Clean normal startup with empty new account/workspace, no false metrics/connections, no placeholder seed login or hidden mock content. UI remains usable, no empty states due to bugs.
6. Honest report of what is truly implemented/tested(mock)/verified(sandbox)/verified(live), failures, exact next steps, no fabricated results.

As QA lead, find problems and repair them, even if they are in code you previously generated. Keep working through failures, verify fixes, and leave the project in a better, clean, stable state. Do not merely summarize this prompt.
