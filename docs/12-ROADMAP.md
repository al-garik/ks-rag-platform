# Product delivery roadmap

**One ordered implementation sequence.** The current task and accepted checkpoints are in [CURRENT](execution/CURRENT.md) and [INDEX](execution/INDEX.md). This is the proposed sequence under [ADR-0008](../decisions/ADR-0008-DELIVERY-CONSOLIDATION.md); owner approval and S00 precede implementation. G000–G002 remain accepted within their actual evidence. Former G005–G025 are technical reference specifications, not independently activatable goals. Never reopen G003/G004/G026/G027.

Each numbered task is one intended bounded outcome, not a time estimate or an instruction to run all tasks in one session. M = moderate; H = substantial integration; C = correctness-critical, with evidence and the applicable principal gate. H/C tasks may need smaller sequential commits/checkpoints once the actual implementation is known; do not split an atomic security/publication invariant into exposed partial behavior. Complexity is provisional, not token estimates. One current task, one lead, one integrated application, one owner preview. Read the indicated references for their full acceptance and non-scope. Missing evidence is BLOCKED, never an implied PASS. Record exact commands and expected results at activation, not speculative future implementation plans.

## S00 — Local engineering readiness

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S00.1 | M | After owner approval, check the installed CLI, effective provider/model settings, focused delegate/tool calls, Playwright rendering and G002 preview. Correct demonstrated setup issues only; record observed facts and limitations; no product code. Stop for owner confirmation before S01. |

Reference: [model routing/setup checks](15-MODEL-ROUTING.md).

## S01 — Persistent and identity foundation

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S01.1 | M | Validate the already-researched SQLAlchemy Core async / asyncpg + Alembic candidate; prove compatible pinned versions, licensing, explicit SQL, transaction rollback and migration/recovery path. Compare alternatives only on a material failed requirement. Decide before persistent schemas. |
| S01.2 | H | Implement real PostgreSQL connection/transaction/migration ownership and readiness conventions. Clean/upgrade migrations, rollback, bounded pool, unavailable DB, restart and dev/test isolation; no domain schemas yet. |
| S01.3 | C | Resolve identity/login identifier, owner-controlled bootstrap/recovery, invitations/binding, opaque revocable session, hashing, token/CSRF/origin/rate-limit policy. Agree owner-facing choices before schema. Prepare the R14 denial matrix and bounded primitive evidence. Actual API/session tests belong to S02/S03; actual event tests S05, catalog/grant tests S07 and egress tests S06. Do not mark unimplemented consumers tested. |

References: [G019](execution/goals/G019.md), [G023](execution/goals/G023.md), [G009](execution/goals/G009.md); R12, early R14, [foundation acceptance](execution/FOUNDATION-ACCEPTANCE.md).

## S02 — First actual signed-in workbench

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S02.1 | C | Implement identity/account/team-membership schema and secure bootstrap/login/logout/session authority. Test real PostgreSQL concurrent bootstrap, restart/interruption, revocation, rotation/fixation, expiry, CSRF, enumeration, rate limits and dev/production fail-closed settings. No fake auth. |
| S02.2 | H | Integrate real setup, sign-in/out, actual signed-in account/preferences and authenticated SPA shell. Use boards 01–03, actual APIs, full-viewport workbench, theme/locale, keyboard/focus and useful errors. Only available tools shown. **Owner checks the real URL** before extending patterns. No separate shell/demo app. |
| S02.3 | C | Implement actual invite issuance/revocation service, redemption UI/API, atomic single use and server-assigned membership/role, audited recovery authority and remaining identity acceptance. Opening links is non-consuming; test expiry, replay, concurrency, tampering, direct denial, token redaction and stale sessions. Protected service tests are sufficient for admin actions until S03 UI; no simulated controls. |

References: [G011](execution/goals/G011.md), [frontend architecture](ui/FRONTEND-ARCHITECTURE.md), docs 01/08/09/13. Applicable R11/R14/A01. First meaningful owner-visible checkpoint is S02.2, not health status.

## S03 — Real people administration

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S03.1 | C | User list/detail, role and account state, session revocation and audit using actual identity authority. Ordinary-user direct API denial and concurrent last-active-admin protection. |
| S03.2 | H | Team and membership management, disabled-team semantics and actual admin UX; test restart and membership changes. Collection grants are not invented here. |
| S03.3 | C | Invitation creation/copy/revoke with role/team/expiry, recovery controls and audit. Complete actual admin-to-invitee browser journey and G018 negative/concurrency cases. Owner inspects real admin UI. |

Reference: [G018](execution/goals/G018.md), A01 and foundation identity/admin evidence.

## S04 — Persistent model configuration

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S04.1 | C | Select and prove credential custody (independent recoverable trust anchor, authenticated encryption or approved secret refs), including wrong/missing key, rotation/recovery and redaction. Decide before persistent credential schema. |
| S04.2 | C | Implement versioned endpoint resources, write-only credentials, trust/protocol settings and actual UI using the verified custody mechanism. Restart, edit/replace, denial, rotation and leakage tests; no outbound calls. |
| S04.3 | H | Real models and operation-specific capability settings, versioning, configuration vs discovery vs verification and dependency checks. No outbound calls yet; no invented availability. |
| S04.4 | C | Real profiles, physical shared capacity pools and endpoint/model limits with stable identities across revisions; pinned immutable effective configuration, edits, conflicts, disablement. Distinguish model selection profiles from collection retrieval/index profiles. |
| S04.5 | M | Explicit local operator seed import through registry authority, no startup overwrite or second registry. Repeat/conflict/secret/restart cases; actual admin UI inspection. |

References: [G014](execution/goals/G014.md), [G024](execution/goals/G024.md), docs 07/08/16; A02 subset. Registry configuration is not live operation verification.

## S05 — Shared durable work

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S05.1 | C | R08 PostgreSQL-first dispatch vs optional wakeup accelerator using existing evidence and bounded probes. Lost ack, restart, ordered snapshot/watermark and reconnect; choose mechanism, no second authority. |
| S05.2 | C | Real job/attempt records, transaction-bound enqueue, legal state/command receipts, lease/fence and restart reconciliation. Test stale worker, duplicate command and lost acknowledgements using isolated technical consumers. |
| S05.3 | C | One authorized event/outbox/SSE path with consistent snapshot, cursor/replay, expiry/resnapshot and state-version dedupe. Real authenticated actor changes/revocation, ordered commits and reconnect tests. No fake product jobs; Activity UI arrives with real producers. |

References: [G007](execution/goals/G007.md), [G017](execution/goals/G017.md); R08, A05/R14 subsets. No full workflow DSL or speculative SDK.

## S06 — Admitted model calls; finish MS0

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S06.1 | C | Resolve remaining G009/R14 egress policy with controlled isolated destinations: explicit trusted LAN/external classification, DNS/redirect/audience/TLS, deadlines, response limits and redaction. No real outbound probe before this and admission evidence. |
| S06.2 | C | R09 uncertain-send proof: provider-observed concurrency, aliases/revisions, cap reductions, crashes before/after send, cancellation/timeout and audited reset. Strict retained occupancy pending verified termination/reset. |
| S06.3 | C | Implement sole Gateway for durable authorized admin operations, pinned credentials/config, global/pool/endpoint/model admission, effects/receipts and redacted diagnostics. Independent principal gate before real traffic. No direct admin HTTP or parallel provider owner. |
| S06.4 | C | Extend the same Gateway with job-fenced sends and stable logical effect identity. Test atomic order with lease rollover, receipt reuse, uncertainty and shared capacity. Complete provider-bound isolated G015 conformance cases feasible here; retain actual producer/UI and cross-workload cases for S08/S11. |
| S06.5 | H | Actual admin verification/discovery action and operation results through the admitted Gateway. Run authorized real reachability/auth/model identity/chat/dense/configured sparse/rerank and other required operation-specific checks. Separate configured/verified/active, prove persistence and denied/stale/capacity paths. Owner sees actual registry workflow. |

References: [G008](execution/goals/G008.md), [G009](execution/goals/G009.md), [G016](execution/goals/G016.md), [G021](execution/goals/G021.md), [G022](execution/goals/G022.md), provider subset of [G015](execution/goals/G015.md). R09/R14, A02/A06, [foundation acceptance](execution/FOUNDATION-ACCEPTANCE.md). Full MS0 only after required live evidence; no blanket inference enablement. If an unavailable endpoint prevents acceptance, record exact blocked operation and obtain explicit owner sequencing decision; do not silently waive or jump. Deterministic library work is technically independent, not a reason to postpone verification by default.

## S07 — Collections, access and real activity

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S07.1 | C | R01 pinned ArcadeDB per-collection namespace lifecycle, constraints, acknowledgement/retry, isolation and restore evidence; no graph SDK freeze. |
| S07.2 | C | Narrow R03/R10 ClickHouse namespace lifecycle and safe readiness probe, cleanup/recovery/isolation. Not full analytics. Both namespaces remain required for ready. |
| S07.3 | C | Real collection creation, owner metadata/sensitivity and durable provisioning saga across both stores. Creation intent/enqueue atomic; no false ready; partial failure, retry/quarantine. Show actual collection state and real Activity detail. Confirm property/authority policy before exposed edits. |
| S07.4 | C | Collection deletion/withdrawal, durable cleanup, immediate revocation and publication fence. Test partial cleanup, restart, duplicate request and quarantine; no resurrection or leaked metadata. |
| S07.5 | C | Safe discovery metadata/catalog, owner/admin preview, explicit user/team grants and revocation. No implicit admin content access. Grant and outbox atomic; authorized replay, stale session/SSE and restart. |
| S07.6 | H | Real request/approve/deny/withdraw workflow through existing grant and notification authority. Actual ordinary/admin browser journeys; no second grant system. Complete applicable G013/A01 evidence. |

References: [G005](execution/goals/G005.md), [G010](execution/goals/G010.md), [G012](execution/goals/G012.md), [G013](execution/goals/G013.md); collection UI subset [G015](execution/goals/G015.md), R01/R03/R10/R14, A01. Actual job controls only when legal and implemented.

## S08 — First real typed published knowledge

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S08.1 | C | R02 exact/lexical publication isolation and physical sealing proof on pinned ArcadeDB: late/ambiguous writes, staged distractors, long reader, replacement/cancel/GC, dependency invalidation, crash. Independent active-only oracle; no post-filter-only top-k. Choose proven topology before production publication. |
| S08.2 | C | Resolve initial supported source format and applicable locator/storage requirements; select and verify persistent blob backend behind interface; streaming/checksum, interrupted upload, isolation, immutability, retention and restore. Retain G020 namespace/seal and applicable first-format/storage prerequisites. |
| S08.3 | H | Implement narrow versioned KU/type/representation/evidence and capability contribution contracts with first real built-in importer declaration, compatible input/output contract, pinned version and actual admin-governed availability. Disabling prevents new use; no dynamic package installer or broad SDK. Confirm proposed per-action metadata/defaults/roles. Actual DocumentCorpus create/organize, optional folders and compatible capability discovery; empty KU no job. Check document/dataset/report substitution without physical unused schemas. |
| S08.4 | C | Real compatible importer UI and backend: authorized destination, actual file upload, effective versioned parser/processing configuration, immutable original, stable artifact/source/revision and staged typed structure/search representation, precise source locator. Initial simple Markdown candidate, settled before S08.2. Do not expose an import action as a usable end-to-end feature until S08.5 can publish and read it. Failed/staged material not readable as published; validate input/limits/checksum/parse, duplicate policy and durable processing. |
| S08.5 | C | Seal, validate membership and atomically select published generation with fence/current grant/base head/outbox. First original and standard structure reader on the real library; authoritatively resolve evidence without producer. Test late writer, lost ack and denied access. Owner uses actual imported source. |
| S08.6 | C | Replacement/withdrawal, duplicate confirmation, old active view until sealed switch, historical locator or honest tombstone, cleanup/pins and failure recovery. Concurrent replacement, cancel vs commit and stale dependency cases. |
| S08.7 | C | Independent batch publication and actual Activity with legal pause/resume/cancel/retry, truthful counters/unknown ETA, restart/reconnect; combine S06 effect conformance and S08 real producers for applicable G015 evidence. Complete-package and advanced review cases remain at their consumers. |

References: [G006](execution/goals/G006.md), [G020](execution/goals/G020.md), [G015](execution/goals/G015.md), docs 02–07/10/11, R01/R02/R05/R07, A03/A04/A05/A11 applicable subsets. No requirement to implement every format, SDK or analytics here. First ingestor is a versioned extension consumer of core services, not parsing hardwired into upload API; no broad plugin installer. Standard reader does not import the producer module. The first publication must be inspectable, not just a successful job.

## S09 — Inspect, relate and retrieve (MS1)

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S09.1 | H | Core standard library/reader, exact revision and representation inspection, structural enumerate/coverage and authorized exact/lexical search, with baseline R02/R06 evidence for any exposed capability. Preserve task context, open another actual source and return; exact evidence navigation. One shared Knowledge Access API for user and future agent; no second search path. |
| S09.2 | C | Resolve source-declared cross-document references against authorized published compatible targets only; missing/ambiguous stays unresolved. Typed relationships with method/origin/validation/lifecycle/dependencies and evidence; replacement immediately hides stale current edges. Bounded graphical neighborhood and accessible list with typed relation/evidence inspector, starting from actual selected object. Never render whole graph or introduce a graph editor. Choose component with real consumer evidence. |
| S09.3 | H | Predeclare small RU/EN related-document corpus, expected evidence and quality/coverage criteria; evaluate exact/BM25, structural completeness, missing facts, contradictory sources, retrieval latency and denial/replacement. Record supported languages/profiles and limitations, not full R06 PASS. |
| S09.4 | C | If owner requires semantic/cross-language discovery for initial MS2 (recommended), implement one verified compatible dense or other justified retrieval profile through the existing Gateway, versioned search generations and per-mode R02 isolation. Evaluate actual RU↔EN and degraded model path; do not require vectors for every object. If a necessary profile fails, record blocker/owner decision; no silent quality downgrade. Sparse/fusion/rerank expansion is capability-specific later. |

References: docs 02/03/06/09/10/11; R01/R02/R05/R06/R07; A03/A07/A10/A11 applicable subsets. MS1 means real authorized publication, inspection, evidence and usable supported discovery, not generic document upload.

## S10 — Initial product agent services

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S10.1 | C | Persistent Tool Registry and actual authorized core read/search/enumerate/traverse/evidence tools with policy/versions, allowed egress and admin controls as applicable. No arbitrary SQL, web proxy or uploaded code execution. Coordinate tool schema with R15-A before freezing interfaces. |
| S10.2 | C | Select leading engine via focused R15-A spike against actual service/tool contracts: license/version, tool schema, bounded Q&A and failure behavior; alternatives only on failed requirement. Resolve interface compatibility before freezing consumer schema. |
| S10.3 | C | Implement bounded working-space/session/run ownership, quotas, lineage, TTL, cleanup and current authorization, using actual Document Assistant needs and selected engine. |
| S10.4 | C | Integrate actual initial agent plugin runtime with one durable job authority, Gateway and governed tools, stable invocation/effect IDs, version pins, checkpoint/receipt/job reconciliation. Engine does not own security, admission or job status. |
| S10.5 | C | R15-A conformance: actual authorized local/permitted cloud compatibility, malformed tools, budgets, cancellation, stale worker/concurrent resume, crashes, broker loss, replay, revocation, uncertainty and durable evidence/results. Record runtime-specific evidence here; final UI/replay/actual workload acceptance at S11. No premature full R15-A, full R15-B or advanced SDK acceptance. |

References: [G025](execution/goals/G025.md), [agent runtime](19-AGENT-RUNTIME.md), docs 05/06/07/08; R15-A, applicable A02/A06/A12/A15. The first actual plugin is the consumer, not a generic runtime framework built in isolation.

## S11 — First useful knowledge agent (MS2)

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S11.1 | H | Actual Apps capability selection → Document Assistant plugin UI, explicit authorized scope, input, start/run and confirmed status. One collection may be exposed initially if agreed; shared contracts support independent multi-collection queries. Plugin owns chat layout/settings, no universal agent form. |
| S11.2 | C | Persist answers and evidence/coverage, citation resolution and source companion while conversation survives switching. Current authorization, strictest lineage, replacement/tombstone and non-entailment distinctions. |
| S11.3 | C | Reopen/reconnect durable sessions, cancel/close distinction, quotas/retention, current revocation and mixed workload admission. Complete applicable R15-A/G015/A05/A06 tests on actual runtime. |
| S11.4 | H | Evaluate against independently predeclared single/multi-document facts, explicit links, conflicts, absent answers, supported RU/EN profiles and citations. Separate retrieval, evidence integrity, semantic support and model quality; record actual thresholds, costs and failures. Owner uses real app; accept only declared capabilities, not pilot readiness. |

References: docs 05/06/08/09/13/19; R15-A, A07/A12/A14/A15 subsets. No generic chatbot success claim or broad format/semantic guarantee.

## S12–S14 — Prove the platform beyond the first chat

These are ordered feature groups, not fully planned implementation tasks. At S11 acceptance, decompose the next group with actual code/evidence.

| Next group | Complexity | Required outcomes |
|---|---|---|
| S12.1 | H | Independent compatible DOCX/Markdown producer into the same supported KU; prove standard retained read/search/evidence with producer disabled/removed, contract-version compatibility. |
| S12.2 | C | Independent intra-/cross-document enricher over existing published representations, not reingestion. Evidence-bearing hypotheses, explicit review, incremental dependency invalidation on replacement. |
| S12.3 | C | First heterogeneous document + typed dataset vertical (CSV candidate). Typed DataAsset and source row/column evidence, actual data viewer, exact scoped count/filter/limited compute via Data API with independent truth. Reuse shared publication, auth and plugin services. |
| S12.4 | C | Cross-KU document/dataset relationships and compatible consumer/agent use of linked exact data and source evidence; preserve ambiguity and review. No clinical hardcoding, auto-merge or arbitrary joins. |
| S13.1 | C | Structured reports: canonical layout with merged/continued tables and precise cell locators, optional semantic interpretation and separately validated observations; actual report reader and specialized review. |
| S13.2 | C | Extend data operations, explicit joins/cardinality, exact decimal/distinct/quantile/null semantics, additional formats/code/terminology as needed. Expand retrieval and graph/enrichment quality. |
| S13.3 | H | Independent composite plugins and broad authoring SDK only after R07; verify package atomicity, config/type compatibility, plugin removal/migration, heterogeneous integration including authorized private corpus and unrelated domains. |
| S14.1 | C | Advanced agent plugins, branching/parallel/HITL, nested budgets and analytical tasks under R15-B/A15. |
| S14.2 | C | Full security/restore quarantine, deletion/retention, RPO/RTO, resource/performance/load, license and release hardening; complete remaining R01–R15/A01–A15 with actual pilot evidence. |

S12 deliberately brings actual heterogeneous interoperability forward immediately after MS2, not after a mature SDK or advanced agents. This is a proposed limited extension of MS3, not full MS4 analytics. R07/R13/A10/A11 plus scoped R03/R05/R10/A09 for S12. R03/R04/R05/R06/R07/R10/R13/A03/A04/A08/A09/A10/A11 for S13. R14/A13 and R15-B/A15, full R/A and release gates for S14. Full cross-collection selection and independent queries (A12) before exposing that capability; no cross-collection persisted graph or arbitrary joins.

## Unchanged obligations and decision points

- PostgreSQL controls identity, publication head, jobs, durable effects/reservations; ArcadeDB owns per-collection graph/native search; ClickHouse analytical values. Both collection namespaces required for readiness; G020 retains G005/G006/G010 and applicable format/storage prerequisites. No alternate authority or temporary direct inference.
- Preserve verified sealed publication, active-only search population for each exposed mode, precise versioned evidence, current authorization, confidentiality and dependency membership. No complete logical target schema up front. Contrasting document, dataset and complex report are contract checks, not a mandate for three implementations before first value.
- All former reference G scope, acceptance and applicable independent principal checks remain binding. R/A status is per tested capability. Full advanced format, multilingual/retrieval, compatibility, analytics, backup/restore and orchestration evidence remains required at its owning group. See [R/A gates](11-RESEARCH-ACCEPTANCE.md) and [foundation](../FOUNDATION.md).
- Resolve exact owner choices at their first schema/behavior boundary: S01.3 identity and invitation binding/recovery; S07.3–6 catalog/sensitivity and mutation policy; S08.2–4 first source format, KU permissions/default precedence; S09.3–4 first retrieval/language quality; S11.1 initial scope. Technical details need evidence, not owner guesses. See [ADR-0008](../decisions/ADR-0008-DELIVERY-CONSOLIDATION.md) for proposed choices. No task can claim an unresolved policy is accepted.
