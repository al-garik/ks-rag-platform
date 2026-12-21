# Implementation acceptance — identity, administration and execution

**S04-R acceptance override:** [recovery plan](S04-R-RECOVERY-PLAN.md) replaces old S04 gates and strict uncertain-send criteria. Live authorized endpoints must be exercised during implementation, not deferred to final acceptance. Historical S01–S04 evidence remains; R0 reconciles dependent S05/S06 gates without activating them.

These are technical contracts and acceptance criteria for tasks in the [ordered roadmap](../12-ROADMAP.md). Read only the applicable section. The roadmap alone owns sequencing. [Engineering workflow](../14-DELIVERY-WORKFLOW.md) owns activation and integration; [research and acceptance](../11-RESEARCH-ACCEPTANCE.md) supplies additional required cases. Exact commands and expected results are recorded before the corresponding task. Actual independent review and fail-closed exposure remain mandatory. No untested consumer passes on a primitive proof.

## S01.1 — PostgreSQL data access and migration tooling decision

- Dependencies: managed environment
- Scope: before persistent control-plane schemas in S01, use [component candidate evidence](../../research/COMPONENT-CANDIDATES.md). The leading established candidate is SQLAlchemy Core async with approved asyncpg and Alembic; ORM is optional. Verify actual compatible versions, commercial-use licenses, explicit SQL, transaction/rollback semantics, migration review/upgrade/recovery and testability. Compare asyncpg plus established migration tooling or other proportionate alternatives only if a material requirement fails or remains unresolved. Do not repeat a general technology survey; record the focused evidence and decision before substrate implementation.
- Excludes: implementing product schemas/migrations, changing the approved managed environment `asyncpg` selection without an engineering reason, and building a custom migration framework absent a demonstrated unmet requirement.
- Deliverables: reproducible comparison, recommended access/migration approach, licensing/version evidence, minimal proof where documentation is insufficient, and decision/ADR updates.
- Acceptance: downstream persistent control-plane schema work names and follows an owner-reviewed established migration path; unresolved compatibility or licensing questions are recorded. No product schema work is performed by this gate.
- Independent review: Quality Engineer; Principal Reviewer only for consequential unresolved architecture or data-integrity risk. See [model routing](../15-MODEL-ROUTING.md).
- Resources: isolated PostgreSQL and synthetic data; no private corpus or credentials.
- Integration: reviewed documentation/ADR commit before S01.2 or any other persistent control-plane schema/migration implementation.

## S01.2 — PostgreSQL control-plane substrate

- Dependencies: managed environment, S01.1
- Scope and deliverables: Implement the access/migration decisions from S01.1: connection lifecycle and bounds, configuration loading, explicit readiness, schema and migration ownership, application transaction/access conventions and isolated integration test resources. Provide a small migration-path verification artifact without persisting user or registry concepts.
- Exclusions: Identity and registry schemas, storage adapters, custom migration subsystem, policy changes.
- Acceptance: Clean and supported upgrade migrations, startup/readiness under dependency failure, transactional rollback, bounded connection/pool lifecycle, restart, ignored/protected configuration and dev/test isolation. Define and verify behavior for concurrent migration attempts and lock contention. Before using non-transactional migration operations, provide an explicit reviewed recovery/compensation plan and fault-injection evidence; the S01.1 transactional DDL proof does not cover them. Record reproducible commands and migration owner roles.
- Independent review: Quality Engineer independently reviews engineering and tests. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Use real PostgreSQL. Consumers own domain schema changes and critical SQL within these transaction/migration conventions.

<a id="s013-and-s061--early-r14-authorization-and-egress-research"></a>

## S01.3 and S04.5a — Early R14 authorization and egress research

- Dependencies: stack baseline transport/auth candidates; managed environment running app and isolated services
- Scope: denial matrix for safe catalog projection, direct API access, grant revocation, stale session/SSE, external egress and admin without content grant.
- Research hypothesis: identity, safe-catalog and delivery boundaries can deny unauthorized direct API, stale session/SSE and prohibited egress without granting admins implicit content reads.
- Reproducible experiments at the owning stages: synthetic identities, direct API calls, revocation during an actual stream, actor/team membership changes, prohibited egress to a controlled local sink, and approved event-field inspection. Before consumer implementation use primitive proofs and denial matrix only; no fake application. Record request/outcome evidence at each consumer.
- Expected observations / decision criteria: all denial paths fail closed and expose no unauthorized field/content. Any bypass disproves the hypothesis and blocks S02/catalog and grants acceptance; full restore R14 is not part of this early increment.
- Excludes: full restore/recovery R14/A13 and implementing authorization.
- Deliverables: cases, ordering assumptions, isolated verification method and unresolved risks.
- Acceptance: each denial maps to observable evidence at the implementing consumer. S01.3 is owner-accepted complete and integrated upstream at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`; the owner-accepted same-session review substitution is recorded in its completion record and is not an independent attestation. S02.1 activation and implementation retain their own prerequisites and independent review gates. S02/S03 verify actual identity/API/session paths, S05 actual event/replay and actor changes, S04.5a controlled egress, S07 actual safe catalog/grants/revocation. No bypass in any exposed capability. Record separate evidence/status; full early R14 scope cannot PASS before all applicable consumers exist.
- Independent review: S01.3 is owner-accepted complete with the same-session review substitution documented in its completion record; this is not an independent attestation. S02.1 and later tasks still require fresh independent Quality Engineer and Principal Reviewer reviews where designated. For S04.5a, use Quality Engineer and Principal Reviewer review if a consequential authorization boundary remains unsettled. See [model routing](../15-MODEL-ROUTING.md).
- Resources: synthetic identities/collections and local endpoints only.
- Integration: gates auth/access acceptance; full restore remains a later goal.


### Foundation prerequisites

Follow owner-approved [ADR-0051](../../decisions/ADR-0051-identity-credentials-and-account-entry.md) and [ADR-0052](../../decisions/ADR-0052-browser-session-and-current-authority.md); no email verification claim or mandatory SMTP. Prove actual identity controls with established primitives and isolated synthetic users. Preserve event/revocation and safe-catalog cases for S05 and the grant consumers.

The historical S04.5a proof established controlled egress. In R1 and R5 regression, prove deny-by-default provider egress and explicit local/private-LAN versus external trust. Controlled isolated destinations exercise approved scope, redirect and address-resolution handling, credential audience, TLS verification, timeouts, response bounds and diagnostic redaction. Include current admin authorization at probe submission and send and operation-specific authorization. Controlled tests are separate from the owner-authorized live S04-R evidence. Preserve full restore requirements for the later R14/A13 gate.

## S02 — Bootstrap, browser identity and invitation redemption

- Dependencies: managed environment, S01.2, S01.3 owner approval/completion (including the owner-accepted same-session review substitution) and upstream integration (completed at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`). Actual consumer-specific denial evidence remains required before exposure; S02.1 still requires its own independent reviews.
- Scope and deliverables: Own identity/account/session, initial team and membership persistence contracts, and invitation lifecycle domain storage and services. Deliver actual browser setup, login/logout, account access, invitation acceptance, recovery and authenticated self-service password change. Include admin-authorized issuance/revocation service used by S03 and create the first administrator only through an explicit local owner-controlled mechanism. Implement selected password hashing, revocable session, rotation/fixation, expiration, account state, CSRF/origin, rate limiting, enumeration controls and server enforcement.
- Exclusions: Public self-registration, default passwords, open first-visitor setup, SMTP, routine admin screens, collection grants and arbitrary RBAC.
- Acceptance: On isolated real PostgreSQL, concurrent bootstrap has one winner, restart and interrupted setup are safe, consumed bootstrap cannot be reused, no permanent bootstrap path. Invite redemption atomically assigns policy-controlled role/team and consumes hashed token once. Link opening never consumes. Verify expiry, revocation, reuse, concurrent redemption, client role tampering, direct API denial, stale sessions and explicit LAN vs secure production profile. Tokens stay out of unnecessary browser, referrer, logs and analytics surfaces. Define audited separate owner recovery and S03 integration.
- **S02.3 authenticated password change:** verify the current password for the session actor using the approved credential profile and admission limits, with exact-origin/CSRF checks and no target-account override. Against real PostgreSQL and in the browser, prove the new password works and the old one fails after commit, prior sessions lose authority, and any retained browser session uses a fresh cookie and CSRF pair under ADR-0052. Check incorrect current password, invalid new password, expired/revoked session, invalid CSRF/origin, rollback, concurrent credential change/recovery, and stale-session denial. No credential material in errors/audit; audit the confirmed change and keep the recovery path distinct.
- Independent review: Quality Engineer, rendered UX Reviewer and focused Principal Reviewer for bootstrap/session/redemption/recovery/password change. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Use synthetic accounts/invites and preserve the approved identity and binding policy. S03 consumes this authority.

- External-review acceptance details: use the [S02.1 brief](S01.3-IDENTITY-REVIEW-HANDOFF.md#s021-activation-brief) for corporate shared-source, targeted abuse, service-level Argon2id capacity, rate-limit measurements, malformed profiles and fail-closed checks. S02.3 owns verified local zero-eligible-admin repair; S03 covers ordinary last-admin and recovery administration. S04/S05/S06 and later knowledge/agent services must separately prove browser expiration/delivery and current durable actor authorization using the [R14 matrix](S01.3-R14-DENIAL-MATRIX.md); those are not identity implementation evidence.

### First real UI increment
S02 owns the first real application frame. Implement actual setup/sign-in and authenticated account/preferences using docs 09/13 and boards 01–03. Reuse the managed application and new visual system; no simulated auth or fictional business destinations. Actual account role from server; account/security operations as supported by identity/authorization/egress policy. Local language/theme is sufficient initially. No generic workspace framework.

Execute in S02.1 secure identity/service implementation, S02.2 actual setup/login/account Workbench and owner live checkpoint, S02.3 invitation redemption, recovery, authenticated password change and remaining acceptance. Preserve all original security/negative tests. An interim preview approval is not full S02 acceptance. S03 uses the same service for admin UI.

## S03 — User, invitation and team administration

- Dependencies: S02
- Scope and deliverables: Deliver real admin console and APIs for user listing/search, role management, invite creation with role/team/constraints and configurable expiry, copy-only URL, state and revoke, team/membership management, enable/disable, administrative password recovery, account/session revocation and audit inspection. Use S02 invitation/session/account authority. Own team management; coordinate invitation membership transaction through the supported identity contract.
- **S03.1 self-service profile:** every account (including existing accounts and admins) can read and edit its own Unicode display name, optional contact email and bounded avatar settings (initials or built-in icon, and color). Store committed values in PostgreSQL under the stable account ID; keep language/theme browser-local. No username editing, email authentication/lookup for recovery, profile-based grants, uploads, external avatar URLs or public profile directory.
- Exclusions: Collection grants/catalog, SMTP, impersonation, password disclosure, irreversible deletion and generalized RBAC.
- Acceptance: Browser plus direct API tests cover pending/accepted/expired/revoked invitations, copy/share and invited registration, every admin operation denied for ordinary users, persistence after restart, disable/re-enable and existing-session revocation, concurrent last-active-admin protection across demotion/disabling, secure password recovery and audit actor/action/target. Disabled teams convey no access. Preserve provenance references.
- **Profile acceptance:** on real PostgreSQL and in the browser, check existing and newly created ordinary/admin accounts; save/reload/restart (including Unicode/Cyrillic names, absent/cleared email and both avatar modes with color); verify explicit save/discard and no success on failed save. Test tampered cross-account writes, username/role/membership changes, invalid avatar and malformed fields, and unauthenticated/expired-session or invalid-CSRF requests. Verify profile changes are visible after authorized re-login from another browser, while language/theme remain local, and that email is never treated as identity, verification or recovery authority.
- Independent review: Quality Engineer, rendered UX Reviewer, focused Principal Reviewer for critical auth/recovery rules. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Synthetic users only. catalog and grants uses real identities/teams, and S04 adds model services to this console.

### Live workbench integration
Extend the real S02 shell; add Admin only for actual authorized admin roles. D53 adds the shared Workbench correction to S03.1 (not a separate stage). Follow [UI acceptance](UI-ACCEPTANCE.md): real Users exemplar and owner checkpoint before replication; apply accepted shell/theme/interaction primitives to all existing screens and complete final rendered acceptance. No reimplementation of accepted identity backend solely for UI. Implement Users/Teams/Invitations with the list/detail and invitation composition from boards 14, contextual actions, actual server data and current authority. No empty future admin sections. Verify actual ordinary/admin sessions, preserve account/preferences and owner review on the fixed preview. Do not conflate admin with content grant.

## S04-R — Managed runtime, registry and UI recovery

Use [S04-R](S04-R-RECOVERY-PLAN.md) for phase boundaries and the [runtime and registry contract](S04-R-RUNTIME-CONTRACT.md) for behavior and migration. The old S04 implementation/acceptance is historical ([INDEX](INDEX.md)). This section consolidates remaining R09/R14, registry, verification and R11 checks; it adds no old reset, approval, activation or artificial layout gate.

- **R0:** sanity-check actual preview and saved registry/config, read-only authorized synthetic calls on six saved models/services, bounded comparison of managed SDK and transport approaches with streaming and TEI typed shape, PostgreSQL/AnyIO evidence, independent technical and rendered visual review of actual interactive component experiments. Record failures separately, owner reviews direction and scope. No R1 implementation or production schema changes.
- **R1/R5 (R09 and R14):** one central async path and single-use physical attempts. Verify current actor, origin, CSRF, trust/forwarding, exact credential audience and current authorization before bytes; canonical path, pinned IP/TLS, no environmental/cloud routing, no hidden retries/redirects or leak. Deny stale/revoked jobs/accounts at the applicable gate. In managed PostgreSQL and deterministic fault tests exercise overlapping, duplicate and independent resource keys including optional endpoint/model/pool scopes, alias/revision edits, cap reductions and increases, multiple processes, bounded fair waiting with no head-of-line blocking, atomic claim, queue expiry, execution timeout, known error, unexpected HTTP status, malformed/oversize responses, abrupt worker and stream close, replay/lost acknowledgement and finite automatic release without administrator action. Treat unknown remote work honestly; no indefinite charge or duplicate replay. Simultaneous provider-observed concurrency must fit current caps for locally tracked work except drains after cap reductions and accepted residual unknown continuation. Repeat all six saved service calls during implementation and at integrated acceptance; report enabled/observed/tested/unsupported separately, with actual text stream, tools, structured output, vision where claimed, dense, learned sparse, and both rerank mappings. Verify connected tool call/result before claiming a roundtrip.
- **R2/R4/R5 (R11/W01–W09):** same project/preview, use actual authorized journeys, controlled isolated accounts for state mutations and fault tests, no demo route. Owner approves consequential visual patterns before replication; independent UX operates rendered screens in different states, languages, themes and sizes; regression for entry, Users, Teams, account, invitations, recovery, system and registry. Optional meaningful regions obey their context, resize/hide, focus and revocation contract; no forced explorer/inspector or status rail.
- **R3/R5:** actual candidate connect/discover before save, authorization/egress/capacity for transient credentials, manual and bulk selection, enable/disable, correct test/health state and invalidation on meaningful edits. Resolve committed versus unknown loss of acknowledgement without extra sends. Migrate from both observed predecessor schemas, preserve exact current configs/custody and protected data, show fresh install and restart, failed migration retains a usable starting state or supported forward repair. Verify fresh vs retained client paths and unchanged identity/current authority; no staged second runtime or registry API. Confirm embedding-space compatibility or explicit reindex in consumers; no silent swap. Add only needed profile/import consumer coverage, with stable IDs, no startup overlay, conflict and repeat through the one registry if implemented.
- **Independent gates:** Quality and Principal for R1, R3 authority/migration and R5; independent UX for affected work, with actual owner preview decisions per phase. R14/A13 restore and S06 job fencing remain separate downstream gates. Controlled evidence does not stand in for live results. Report BLOCKED/NOT RUN honestly.

<a id="s0414--persistent-model-registry-and-credentials"></a>
<a id="s045b--r09-uncertain-send-capacity-research"></a>
<a id="s045c--shared-model-gateway-for-admitted-provider-effects"></a>
<a id="s045d--administrator-verification-and-first-real-live-vertical"></a>

**Historical links:** Earlier checklists at these anchors are no longer active. See the [archived registry contract](S04-REGISTRY-CONTRACT.md) and [execution ledger](INDEX.md) for prior evidence.

## S05.1 — R08 durable jobs and realtime research

- Dependencies: stack baseline service candidates; managed environment isolated PostgreSQL/optional queue environment
- Scope: compare PostgreSQL-first dispatch with optional wakeup accelerator; committed snapshot/watermark, lost acknowledgements, restart, duplicate/loss and reconnect.
- Research hypothesis: PostgreSQL-authoritative dispatch meets the accepted job/event behavior without an accelerator, or Valkey adds a measurable benefit without changing authority or recovery guarantees.
- Reproducible experiment: run deterministic jobs/workers with commit-order inversion, lost ack, duplicate/lost wakeup, broker restart, expired reconnect cursor, pause/cancel and terminal commit; capture event sequence, final record, commands and resource use for both candidates where needed.
- Expected observations / decision criteria: verify R08 scenarios and compare cost/responsiveness. Either candidate may be rejected; commit the reproducible evidence and select only a supported option with no unapproved durability tradeoff.
- Excludes: production job service and agent runtime.
- Deliverables: deterministic experiment and queue/notification decision evidence.
- Acceptance: fake provider/job survives restart and lost ack; reconnect cannot skip committed visible events; Valkey justified only by material benefit.
- Independent review: Quality Engineer; Principal Reviewer if durable authority/fencing conflict arises. See [model routing](../15-MODEL-ROUTING.md).
- Resources: synthetic jobs, fixed isolated test slot.
- Integration: gates S05 dispatch/realtime and queue/wakeup choice, which collection lifecycle/catalog and grants/execution conformance consume through S05; it does not gate independent namespace research or R09 capacity research.

## S05 — Shared durable Job Manager and event delivery core

- Dependencies: managed environment isolated services, S05.1 accepted R08 evidence, identity/event policy and scoped early R14 evidence, S02 identity/session foundation, S01.2 PostgreSQL substrate
- Scope: implement the sole PostgreSQL-authoritative job/attempt records, idempotent enqueue and command receipt, leases/fence issuance and verification, worker restart reconciliation, progress/terminal state, bounded history, transactional event outbox, committed snapshot/watermark, authorized event replay/SSE and resnapshot on expired cursor. Expose transaction-bound enqueue/event append for domain writes and a current execution-fence verification contract for S06.1. S06.1 extends the recovered Gateway to order durable job send authorization atomically with lease rollover using this authority. Support narrow collection-provision jobs and user access notifications through the same mechanisms.
- Excludes: collection saga semantics (collection lifecycle), access request/grant semantics (catalog and grants), model calls/admission/effects (S04-R), workflow-specific handlers, generic workflow DSL, full pause/resume/cancel/checkpoint UX (extended in execution conformance).
- Deliverables: one shared Job Manager API/schema, one event/SSE implementation and recovery tests used by collection lifecycle, catalog and grants and execution conformance.
- Acceptance: process restart recovers authoritative job status; lease rollover durably invalidates the previous fence, demonstrated with a deterministic test consumer; concurrent/stale command IDs cannot create false outcomes; domain enqueue/event writes can share the caller's PostgreSQL transaction; commit-ordered replay does not skip visible events; expired cursor yields a current authorized snapshot; authorization is checked at emission and detail fetch; access notifications cannot leak private request details; no consumer implements a competing queue, lifecycle, replay or SSE path. Provider-send rejection using this contract is accepted in S06.1, not required to accept S05.
- Independent review: Quality Engineer; mandatory Principal Reviewer for durable ordering and authorization invariants. See [model routing](../15-MODEL-ROUTING.md).
- Resources: managed environment actual PostgreSQL and selected queue/wakeup, isolated test namespace and fixed test slot; synthetic jobs/events only.
- Integration: collection lifecycle binds lifecycle intent to shared enqueue transaction; catalog and grants binds grants to shared event append; execution conformance verifies the same central job transitions for pause/resume/cancel/checkpoint in isolated conformance tests, using recovered Gateway effect receipts and S06.1 fence checks; actual Activity reads real job state. Preserve R08 negative outcome and select mechanism only on evidence.

## S06.1 — Job-bound provider effects

- Dependencies: accepted S04-R5 and S05
- Scope and deliverables: Extend the same Model Gateway to job callers using the S05 lease/fence authority. Share adapters, effects, reservations, snapshots, egress and diagnostics. Order durable send permission atomically against lease rollover and preserve stable logical effect identity through retries/recovery.
- Exclusions: Separate gateway or reservations, job lifecycle, broad agent execution and feature-specific workflows.
- Acceptance: Prove zero sends when rollover wins and locally bounded occupancy and automatic expiry if authorized send wins with unknown outcome. Reuse durable receipts without repeated effects, preserve all caps across admin/jobs, reject stale current policy and fences, verify crash/replay and audited uncertain handling.
- Independent review: Quality Engineer and mandatory Principal Reviewer for capacity/fencing. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Synthetic fault tests with managed environment PostgreSQL. execution conformance and eventual job-based provider consumers require this extension.

## S06.2 — Integrated MS0 acceptance

- Dependencies: accepted S04-R5, S05, S06.1. Complete [foundation acceptance](FOUNDATION-ACCEPTANCE.md), R09/R14 and applicable A02/A06.
- Verify shared admission across actual admin operations and isolated job consumers, current authority/fence/restart, unchanged actual registry UX and required authorized real chat/tool, dense, learned-sparse and rerank evidence on the resulting integrated path. Reuse unchanged evidence; repeat affected safety/contract and representative live checks. Missing evidence is BLOCKED, never PASS. Independent Quality, Principal and rendered UX review as applicable, owner acceptance. Actual downstream mixed workloads remain at S08/S11.

