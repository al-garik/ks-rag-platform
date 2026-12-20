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

At S04.5a, before the Gateway consumes it, establish deny-by-default provider egress and explicit local/private-LAN versus external trust. Controlled isolated destinations exercise approved scope, redirect and address-resolution handling, credential audience, TLS verification, timeouts, response bounds and diagnostic redaction. Include current admin authorization at probe submission and send and operation-specific authorization. Do not send real requests in this research. S04.5c/S04.5d depend on favorable required evidence. Preserve full restore requirements for the later R14/A13 gate.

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

## S04.1–4 — Persistent model registry and credentials

- Ordered task boundaries and individual acceptance: [S04 registry contract](S04-REGISTRY-CONTRACT.md). S04.1 is the executable custody decision; S04.1b is the isolated adapter/operation proof before schemas; S04.2a/b are pools and endpoints, S04.3 endpoint-first model registration/bindings and S04.4 direct immutable resolution. Profiles and import arrive after the initial admitted verification (S04.6a/b). Apply integrated requirements progressively, not as repeated whole-registry gates.
- Dependencies: accepted S03, S01.2 and identity/authorization policy; controlled egress/admission evidence precedes real outbound use in S04.5a–c.
- Scope and deliverables: Own PostgreSQL endpoints, provider/protocol/operation settings, model registrations/revisions and operation bindings, capability settings, independent endpoint caps and explicitly shared pools. Deliver real admin UI grouped by user tasks. Support version-aware edits, dependency checks, validation, explicit activation/disablement, audit, pinned immutable effective snapshots and write-only credential replacement. Select and verify encrypted-at-rest or approved secret references with independent key/trust provisioning, backup, rotation and recovery. Configuration supports unknown/configured/discovered/observed/verified distinctions.
- Exclusions: Profiles and import (S04.6a/b), live probes (S04.5d), outbound invocation/admission (S04.5c), tool registry (S10.1), and normal runtime availability before downstream gates.
- Acceptance: On empty files-free install and restart, create/edit endpoints with multiple model IDs, manage pools, bindings and capability-specific settings, handle conflict/invalid/dependent configuration, version/replace credentials, preserve immutable effective references and explicit disablement. Distinguish immutable settings and exact credential references from current eligibility and stable capacity keys; prove concurrent resolution and preserve pins without authorizing future sends. Validate types and compatibility where known. Wrong/missing decryption key fails closed. Inspect API/log/export/client/Git checks for secret exclusion. UI accurately reports verification as unavailable until S04.5d.
- Independent review: Quality Engineer, rendered UX Reviewer, focused Principal Reviewer for custody and version/capacity identity. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Operations include chat, dense, learned sparse and rerank; reasoning, vision, tool calling, structured outputs and streaming are operation-specific capabilities, distinct from adapter support and evidence. Cover applicable token/batch, protocol/stream/tool/structured output, embedding metric/dimension/prefix, sparse tokenizer and reranking contracts. Use explicit synthetic state; import uses only the supported registry interface.

### Live workbench integration
Extend actual S03 administration with Endpoints, Models and Capacity pools, with bindings and associated pools/endpoints shown from model details; Profiles in S04.6a. Follow boards 15–16 and docs 09/13; make relationships and capability-specific settings navigable, secrets write-only, state/version/activation explicit. Do not reduce the registry to an alias list. Verification remains unavailable until S04.5d; no synthetic provider probe, success or runtime availability. Owner and independent UX review of the actual registry.

## S04.5b — R09 uncertain-send capacity research

- Dependencies: managed environment isolated PostgreSQL and fake provider; independent of S05.1 queue/event research
- Scope: shared physical capacity across aliases/revisions; timeout, worker/gateway restart, cancellation and reset around provider send/receipt.
- Research hypothesis: shared physical-capacity identity and durable pre-send reservations enforce provider-observed limits through ambiguous calls; the strict D36 default is implementable.
- Reproducible experiment: fake provider records overlap across independent cap=1/cap=2 binding pools on one endpoint, an aggregate route pool cap=2/3, a cross-endpoint alias to the same additional pool, and duplicate references to a pool counted once while injecting failure before send, after send/before receipt, timeout, cancellation, worker/gateway restart, alias/revision change and audited reset.
- Expected observations / decision criteria: provider-observed concurrency never exceeds the active cap at admission; after a cap reduction, existing in-flight work may drain but no new call is admitted until all counted occupancy, including uncertain reservations, is below the new cap. Uncertain sends retain reservations until confirmed termination or verified audited reset. Any breach disproves the hypothesis, is accepted research evidence, and blocks S04.5c until the contract is corrected with required owner approval.
- Excludes: real product endpoint traffic and production gateway implementation.
- Deliverables: fake-provider fault experiment, capacity identity proposal and evidence.
- Acceptance: provider-observed concurrency stays within caps across aliases/revisions; after live cap reduction, admit no new call until all counted occupancy, including uncertain reservations, is below the new cap; uncertain calls keep reservations until confirmed termination or verified audited reset; no blind retry; relevant A06 cases pass.
- Independent review: Quality Engineer; mandatory Principal Reviewer for critical admission. See [model routing](../15-MODEL-ROUTING.md).
- Resources: deterministic fake provider and bounded workers; no credentials.
- Integration: gates admitted effects in S04.5c/S04.5d/S06.1 and conformance in execution conformance. S04.1–4 configuration does not perform real provider calls. Distinct endpoint capacity and deduplicated applicable pools; connection probes omit model binding pools.


Before S04.5c, also show durable non-job effect identity and receipts, process restart, duplicate submission, uncertain outcome reconciliation, and admission across new config versions. Identify which guarantees need a shared S05.1/S05 primitive before first outbound calls, if any. Separately preserve the job attempt/lease rollover cases for S06.1.

## S04.5c — Shared Model Gateway for admitted provider effects

- Dependencies: stack baseline, S04.5b favorable R09 evidence, identity/authorization/egress policy applicable identity and egress evidence (S01/S02/S04.5a), S04.1–4, S01.2. The first non-job administrator path needs durable effect records, not a second Job Manager. Move an indispensable S05 primitive earlier only if the R09 proof requires it; then reuse it.
- Scope: sole governed provider invocation owner; reuse the selected operation-specific adapters and boundary-controlled transport. Consume the S04.4 immutable resolution contract and stable capacity keys; resolve and pin versioned candidate configuration, exact credential version, operation/capability and adapter version, explicit operation path and approved egress. Never treat a historical pin as current send authority or create new capacity identities merely by revising configuration. Recheck current actor authorization and current eligibility at durable send authorization. Use a durable app-owned operation identity and distinct send-attempt identity for bounded candidate verification. Atomically enforce the endpoint limit and each distinct applicable pool limit in PostgreSQL across versions and processes. The S04.5d owner correction supersedes the older installation-wide limit: no hidden shared verification cap. Test that an unrelated endpoint can complete a request while an uncertain attempt still holds the affected endpoint and pools. Record effect and reservation before send, reconcile durable receipts and redact diagnostics. Bounded deadlines/response limits and provider-specific confirmed termination rules. Implement the supported adapters justified by authorized operation coverage.
- Exclusions: job-bound calls until S06.1, registry or UI ownership, general remote HTTP access, normal workloads, real live acceptance in this goal.
- Acceptance: denial after actor revoke, candidate hard block/change, trust/credential revocation or capacity disable before admission, duplicate action/replay and durable receipt, no send on policy/capacity refusal, provider-observed caps including shared aliases across processes and revisions, correct cap reduction/drain, crash before send and after send before receipt, retry/cancel/timeout uncertainty, restart reconciliation, capacity held until confirmed termination or verified audited operator reset. Exercise bounded egress and response behavior with controlled isolated fixtures. A supported provider control-plane operation also uses this path and applicable caps. Current authorization gates result exposure. Snapshot credentials and immutable request configuration without leaking secrets. Neither a client disconnect nor local lease/timeout confirms provider termination.
- Independent review: Quality Engineer and mandatory Principal Reviewer for capacity/effect/security before real use. See [model routing](../15-MODEL-ROUTING.md).
- Integration: S04.5d consumes only this path. S06.1 extends it with S05 job fencing. S04.5c owns the one durable provider ledger and reservation mechanism.
- Activation: record exact integrated base/status, selected contract and reproducible fault suite. Use managed environment isolated test services and deterministic provider; stop on unproven shared durability, egress, provider contract or physical capacity identity. Review and integrate only after passing evidence.

## S04.5d — Administrator verification and first real live vertical

- Dependencies: S04.5c, S04.4, S03
- Scope and deliverables: Deliver candidate verification action/status and redacted operation results within the real registry UI. Route every authorized request through S04.5c. Run explicit bounded synthetic live tests before profiles/import. Complete overall foundation acceptance at S06.2.
- Exclusions: Direct admin HTTP, ordinary inference enablement by testing, networking outside authorized registry IDs, confidential inputs and fake live acceptance.
- Acceptance: Demonstrate authorized actual reachability, authentication, discovery when supported (manual exact IDs otherwise), actual chat/tool roundtrip, dense, learned sparse and rerank progressively; feature-specific probes per S04 contract. First real manual configuration; remaining required approved endpoints can be imported and verified in S04.6b. Distinguish each verified response contract from generic HTTP success. Test denied requests, unavailable capabilities, failed auth, stale actor/config, timeout and uncertain state via isolation. Confirm no secrets in diagnostics, activation separate and saved candidate/revision and results persist. Required missing live evidence blocks MS0 at S06.2; record precise blocked prerequisite. No false pass.
- Independent review: Quality Engineer, rendered UX Reviewer and Principal Reviewer validating S04.5c guarantees on the actual route. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Authorized product endpoints only with trusted loader per doc 16, never engineering model credentials. Record sanitized operation-level live results separately from fake-provider contract evidence.

### First live endpoint preflight

Before the first approved live send, confirm the exact revision has independent egress approval, usable custody and compatible policy; use only the authorized endpoints and synthetic inputs already required above. In isolation, demonstrate that the real verification workflow exposes refusal, retained capacity and verified recovery honestly. The default global cap is one, and an ambiguous send or a provider rejection without confirmed termination can prevent unrelated verification attempts from being admitted. Establish the verified operator recovery procedure for the first live route: independently establish cessation and exact-sender quiescence, then conditionally record audited reconciliation in the existing ledger. An unconfigured verifier fails closed. If the route cannot meet these requirements, record the live check as blocked. No blind resend, automatic release on timeout, or cap increase as a substitute for reconciliation.

### Live workbench integration

Use the existing Endpoint and Model inspectors, approved shared controls and feedback, and docs 09/13. Show the action and current eligibility beside its target, with an actionable explanation for missing/mismatched approval, unavailable credentials or unsupported saved policy. Keep dated operation results in context; use the shared toast for confirmed outcomes only. Preserve authorized selection and drafts across navigation, resizing and inspector close/reopen, and clear affected state on authority loss. Obtain owner review of the first rendered workflow on the managed preview before applying the pattern elsewhere; cover applicable W01–W09, including keyboard, EN/RU and both themes. No fixture routes, simulated success or second SSE/job manager.

Exercise the real authorized route in isolation: duplicate submit or lost acknowledgement yields one effect; refresh and navigation recover the original result, not a new effect; stale revisions retain historical evidence without current success; at-capacity and expired-before-send have distinct truthful feedback; timeout or interrupted streaming after possible handoff shows unconfirmed outcome and retained capacity, with no blind retry. Cancellation must distinguish preventing a queued send from requesting cancellation of an admitted attempt. Verify before-send denials and auth loss on replay with safe diagnostics. Keep approval, connection/auth, discovery (where offered), exact operation or feature evidence, and explicit activation independently observable. Retain all required operation-specific live tests and record that evidence separately.

For the corrected embedding setup, prove an inactive dense or sparse candidate saves without advanced metadata and cannot resolve as executable while incomplete. Prove what the live service reports versus what an operation probe observes; neither fills unproven compatibility values or overwrites administrator edits. Native TEI rerank must be verified against its own wire contract, not treated as compatible with Cohere on the basis of the path alone.

## S04.6a — Selection profiles

- Dependencies: S04.4 and S04.5d.
- Extend the same resolver for named versioned choices of exact operation binding, validated defaults and allowed overrides. Test dependency failures, explicit repair, concurrent revision resolution, restart and alias capacity identity; actual UI and focused Quality/UX review. Do not select different model automatically or encode knowledge index, collection or agent roles here. No second resolver; profiles use the existing Gateway.


## S04.6b — Explicit model registry seed transition

- Dependencies: S04.5d and S04.6a, stack baseline
- Scope and deliverables: Provide an explicit local operator import through the persistent registry write contract. Validate schema, explicit topology mapping for legacy IDs, IDs and references, resolve authorized secret references server-side, report redacted results and detect conflicts.
- Exclusions: Automatic startup ingest, dual runtime registry, credential rotation or activation on import, destructive updates to local files.
- Acceptance: With safe fixtures, repeated import does not overwrite edited definitions, re-enable disabled configs or rotate existing secrets. Exercise bad refs, conflict, unavailable secret, interrupted import and restart. Fresh install without files remains usable. Verify approved actual local import with no values in evidence where authorized.
- Independent review: Quality Engineer; focused independent Principal Reviewer for credential review if trust boundary changes. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Keep actual seeds local. Use the existing S04.5d UI/Gateway for remaining real operation verification; no second provider testing path.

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
- Scope: implement the sole PostgreSQL-authoritative job/attempt records, idempotent enqueue and command receipt, leases/fence issuance and verification, worker restart reconciliation, progress/terminal state, bounded history, transactional event outbox, committed snapshot/watermark, authorized event replay/SSE and resnapshot on expired cursor. Expose transaction-bound enqueue/event append for domain writes and a current execution-fence verification contract for S06.1. S06.1 extends S04.5c to order durable job send authorization atomically with lease rollover using this authority. Support narrow collection-provision jobs and user access notifications through the same mechanisms.
- Excludes: collection saga semantics (collection lifecycle), access request/grant semantics (catalog and grants), model calls/admission/effects (S04.5c), workflow-specific handlers, generic workflow DSL, full pause/resume/cancel/checkpoint UX (extended in execution conformance).
- Deliverables: one shared Job Manager API/schema, one event/SSE implementation and recovery tests used by collection lifecycle, catalog and grants and execution conformance.
- Acceptance: process restart recovers authoritative job status; lease rollover durably invalidates the previous fence, demonstrated with a deterministic test consumer; concurrent/stale command IDs cannot create false outcomes; domain enqueue/event writes can share the caller's PostgreSQL transaction; commit-ordered replay does not skip visible events; expired cursor yields a current authorized snapshot; authorization is checked at emission and detail fetch; access notifications cannot leak private request details; no consumer implements a competing queue, lifecycle, replay or SSE path. Provider-send rejection using this contract is accepted in S06.1, not required to accept S05.
- Independent review: Quality Engineer; mandatory Principal Reviewer for durable ordering and authorization invariants. See [model routing](../15-MODEL-ROUTING.md).
- Resources: managed environment actual PostgreSQL and selected queue/wakeup, isolated test namespace and fixed test slot; synthetic jobs/events only.
- Integration: collection lifecycle binds lifecycle intent to shared enqueue transaction; catalog and grants binds grants to shared event append; execution conformance verifies the same central job transitions for pause/resume/cancel/checkpoint in isolated conformance tests, using S04.5c effect receipts and S06.1 fence checks; actual Activity reads real job state. Preserve R08 negative outcome and select mechanism only on evidence.

## S06.1 — Job-bound provider effects

- Dependencies: S04.5c, S05, S04.5b
- Scope and deliverables: Extend the same Model Gateway to job callers using the S05 lease/fence authority. Share adapters, effects, reservations, snapshots, egress and diagnostics. Order durable send permission atomically against lease rollover and preserve stable logical effect identity through retries/recovery.
- Exclusions: Separate gateway or reservations, job lifecycle, broad agent execution and feature-specific workflows.
- Acceptance: Prove zero sends when rollover wins and retained occupancy if authorized send wins with unknown outcome. Reuse durable receipts without repeated effects, preserve all caps across admin/jobs, reject stale current policy and fences, verify crash/replay and audited uncertain handling.
- Independent review: Quality Engineer and mandatory Principal Reviewer for capacity/fencing. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Synthetic fault tests with managed environment PostgreSQL. execution conformance and eventual job-based provider consumers require this extension.

## S06.2 — Integrated MS0 acceptance

- Dependencies: S04.6b, S05, S06.1. Complete [foundation acceptance](FOUNDATION-ACCEPTANCE.md), R09/R14 and applicable A02/A06.
- Verify shared admission across actual admin operations and isolated job consumers, current authority/fence/restart, unchanged actual registry UX and required authorized real chat/tool, dense, learned-sparse and rerank evidence on the resulting integrated path. Reuse unchanged evidence; repeat affected safety/contract and representative live checks. Missing evidence is BLOCKED, never PASS. Independent Quality, Principal and rendered UX review as applicable, owner acceptance. Actual downstream mixed workloads remain at S08/S11.

