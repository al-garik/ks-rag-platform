# Product delivery roadmap

**One ordered implementation sequence.** [CURRENT](execution/CURRENT.md) records the only task to activate; [INDEX](execution/INDEX.md) records integrated outcomes. [Product and architecture decisions](DECISIONS.md) and [technical acceptance](execution/PLATFORM-ACCEPTANCE.md) / [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md) define requirements. The owner has selected DOCX and PDF as the first formats, and full initial retrieval (exact, BM25, dense, sparse, hybrid/fusion reranking and graph-assisted discovery). The existing managed development environment is the technical starting point. Owner confirmation of integration and S00 precede implementation.

Each numbered task is one intended bounded outcome, not a time estimate or an instruction to run all tasks in one session. M = moderate; H = substantial integration; C = correctness-critical, with evidence and the applicable principal gate. H/C tasks may need smaller sequential commits/checkpoints once the actual implementation is known; do not split an atomic security/publication invariant into exposed partial behavior. Complexity is provisional, not token estimates. One current task, one lead, one integrated application, one owner preview. Read the indicated technical contracts for full acceptance and non-scope. Use [component candidates](../research/COMPONENT-CANDIDATES.md) and existing technical evidence before proposing replacements. Missing evidence is BLOCKED, never an implied PASS. Record exact commands and expected results at activation, not speculative future implementation plans.

## S00 — Local engineering readiness

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S00.1 | M | After owner approval, check the installed CLI, effective provider/model settings, focused delegate/tool calls, Playwright rendering and managed environment preview. Correct demonstrated setup issues only; record observed facts and limitations; no product code. Inventory authorized product endpoint declarations and intended operation coverage (no secret values or live product calls); flag missing chat/tool, dense, learned-sparse or rerank capabilities early. Stop for owner confirmation before S01. |

Reference: [model routing/setup checks](15-MODEL-ROUTING.md).

## S01 — Persistent and identity foundation

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S01.1 | M | Validate the already-researched SQLAlchemy Core async / asyncpg + Alembic candidate; prove compatible pinned versions, licensing, explicit SQL, transaction rollback and migration/recovery path. Compare alternatives only on a material failed requirement. Decide before persistent schemas. |
| S01.2 | H | Implement real PostgreSQL connection/transaction/migration ownership and readiness conventions. Clean/upgrade migrations, rollback, bounded pool, unavailable DB, restart and dev/test isolation; no domain schemas yet. |
| S01.3 | C | Resolve identity/login identifier, owner-controlled bootstrap/recovery, invitations/binding, opaque revocable session, hashing, token/CSRF/origin/rate-limit policy. Agree owner-facing choices before schema. Prepare the R14 denial matrix and bounded primitive evidence. Actual API/session tests belong to S02/S03; actual event tests S05, catalog/grant tests S07 and egress tests S06. Do not mark unimplemented consumers tested. |

References: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md); R12, early R14, [foundation acceptance](execution/FOUNDATION-ACCEPTANCE.md).

## S02 — First actual signed-in workbench

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S02.1 | C | Implement identity/account/team-membership schema and secure bootstrap/login/logout/session authority. Test real PostgreSQL concurrent bootstrap, restart/interruption, revocation, rotation/fixation, expiry, CSRF, enumeration, rate limits and dev/production fail-closed settings. No fake auth. |
| S02.2 | H | Integrate real setup, sign-in/out, actual signed-in account/preferences and authenticated SPA shell. Use boards 01–03, actual APIs, full-viewport workbench, theme/locale, keyboard/focus and useful errors. Only available tools shown. **Owner checks the real URL** before extending patterns. No separate shell/demo app. |
| S02.3 | C | Implement actual invite issuance/revocation service, redemption UI/API, atomic single use and server-assigned membership/role, audited recovery authority and remaining identity acceptance. Opening links is non-consuming; test expiry, replay, concurrency, tampering, direct denial, token redaction and stale sessions. Protected service tests are sufficient for admin actions until S03 UI; no simulated controls. |

References: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md); [frontend architecture](ui/FRONTEND-ARCHITECTURE.md), docs 01/08/09/13. Applicable R11/R14/A01. First meaningful owner-visible checkpoint is S02.2, not health status.

## S03 — Real people administration

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S03.1 | C | User list/detail, role and account state, session revocation and audit using actual identity authority. Ordinary-user direct API denial and concurrent last-active-admin protection. |
| S03.2 | H | Team and membership management, disabled-team semantics and actual admin UX; test restart and membership changes. Collection grants are not invented here. |
| S03.3 | C | Invitation creation/copy/revoke with role/team/expiry, recovery controls and audit. Complete actual admin-to-invitee browser journey and people administration negative/concurrency cases. Owner inspects real admin UI. |

Reference: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md), A01 and foundation identity/admin evidence.

## S04 — Persistent model configuration

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S04.1 | C | Select and prove credential custody (independent recoverable trust anchor, authenticated encryption or approved secret refs), including wrong/missing key, rotation/recovery and redaction. Decide before persistent credential schema. |
| S04.2 | C | Implement versioned endpoint resources, write-only credentials, trust/protocol settings and actual UI using the verified custody mechanism. Restart, edit/replace, denial, rotation and leakage tests; no outbound calls. |
| S04.3 | H | Real models and operation-specific capability settings, versioning, configuration vs discovery vs verification and dependency checks. No outbound calls yet; no invented availability. |
| S04.4 | C | Real profiles, physical shared capacity pools and endpoint/model limits with stable identities across revisions; pinned immutable effective configuration, edits, conflicts, disablement. Distinguish model selection profiles from collection retrieval/index profiles. |
| S04.5 | M | Explicit local operator seed import through registry authority, no startup overwrite or second registry. Repeat/conflict/secret/restart cases; actual admin UI inspection. |

References: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md); docs 07/08/16; A02 subset. Registry configuration is not live operation verification.

## S05 — Shared durable work

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S05.1 | C | R08 PostgreSQL-first dispatch vs optional wakeup accelerator using existing evidence and bounded probes. Lost ack, restart, ordered snapshot/watermark and reconnect; choose mechanism, no second authority. |
| S05.2 | C | Real job/attempt records, transaction-bound enqueue, legal state/command receipts, lease/fence and restart reconciliation. Test stale worker, duplicate command and lost acknowledgements using isolated technical consumers. |
| S05.3 | C | One authorized event/outbox/SSE path with consistent snapshot, cursor/replay, expiry/resnapshot and state-version dedupe. Real authenticated actor changes/revocation, ordered commits and reconnect tests. No fake product jobs; Activity UI arrives with real producers. |

References: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md); R08, A05/R14 subsets. No full workflow DSL or speculative SDK.

## S06 — Admitted model calls; finish MS0

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S06.1 | C | Resolve remaining R14 egress policy with controlled isolated destinations: explicit trusted LAN/external classification, DNS/redirect/audience/TLS, deadlines, response limits and redaction. No real outbound probe before this and admission evidence. |
| S06.2 | C | R09 uncertain-send proof: provider-observed concurrency, aliases/revisions, cap reductions, crashes before/after send, cancellation/timeout and audited reset. Strict retained occupancy pending verified termination/reset. |
| S06.3 | C | Implement sole Gateway for durable authorized admin operations, pinned credentials/config, global/pool/endpoint/model admission, effects/receipts and redacted diagnostics. Independent principal gate before real traffic. No direct admin HTTP or parallel provider owner. |
| S06.4 | C | Extend the same Gateway with job-fenced sends and stable logical effect identity. Test atomic order with lease rollover, receipt reuse, uncertainty and shared capacity. Complete provider-bound isolated execution conformance cases feasible here; retain actual producer/UI and cross-workload cases for S08/S11. |
| S06.5 | H | Actual admin verification/discovery action and operation results through the admitted Gateway. Run authorized real reachability/auth/model identity/chat/tool-calling, dense, learned-sparse and rerank and other required operation-specific checks. Separate configured/verified/active, prove persistence and denied/stale/capacity paths. Owner sees actual registry workflow. |

References: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md), [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md); R09/R14, A02/A06, [foundation acceptance](execution/FOUNDATION-ACCEPTANCE.md). Full MS0 only after required live evidence; no blanket inference enablement. If an unavailable endpoint prevents acceptance, record exact blocked operation and obtain explicit owner sequencing decision; do not silently waive or jump. Deterministic library work is technically independent, not a reason to postpone verification by default.

## S07 — Research heterogeneous graph, storage and retrieval; then implement collections

The research here precedes production graph/schema/index choices. Use isolated actual pinned services and small, independently expected fixtures, not a second application. Complete graph/storage design using independently chosen heterogeneous contracts and subject domains before production knowledge schemas. The first source formats must not determine the shared architecture. The first collection UI uses the verified namespace and security contracts. See [graph engineering contract](10-ARCADEDB.md).

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S07.1 | C | Prove ArcadeDB per-collection namespace lifecycle, constraints, acknowledgement/retry, isolation and restore on the actual pinned release. |
| S07.2 | C | Prove ClickHouse namespace lifecycle and safe readiness probe, cleanup/recovery/isolation. Both namespaces required for ready. |
| S07.3 | H | Derive knowledge and access requirements from contrasting actual artifacts: the agreed DOCX/PDF inputs, plus independent keyed, nested and graph/network-shaped structures and typed analytical data. Verify source/representation addressing, compatibility, metadata, semantic granularity, coverage, extraction/OCR selection criteria and required operations. Distinguish format-specific fidelity from universal identity and semantic contracts. |
| S07.4 | C | Design and compare versioned logical and candidate physical graph models: vertex/document/regular-edge types, field schemas and metadata, IDs, addressable members, provenance, dependencies, direction/cardinality, index and traversal contracts. Map contrasting inputs and independently typed representations to graph, analytical storage and blob references. Derive representative queries and negative cases; verify that no format, domain, corpus category or backing store fixes core knowledge types. |
| S07.5 | C | Execute real ArcadeDB schema/graph and cross-store probes. Validate type inheritance, index constraints, bidirectional adjacency, stable IDs, relation properties, graph granularity/degree, typed cross-store logical refs and exact addressable-member resolution via core, including exact typed operations in ClickHouse; no arbitrary cross-store or cross-collection joins. Measure alternatives, write schema and query evidence, independent expected results. Include replacement/invalid dependency scenarios. Use checksum-verified isolated fixture bytes during the proof; do not select a production blob backend before S08.1. |
| S07.6 | C | Execute full retrieval experiment on those fixtures: exact/filters, native BM25, dense, learned sparse, configurable hybrid/fusion, model rerank and bounded graph expansion. Verify actual query/API semantics and RU/EN profiles; use real approved encoders/reranker through the admitted Gateway for bounded isolated synthetic fixtures, and independent scoring oracles where relevant. Set reference cases, acceptance thresholds and resource envelope before comparing. Select candidate indexing/retrieval topology, not a generic vector-store replacement. |
| S07.7 | C | Prove verified immutable sealing and publication/search isolation for every mode, not merely post-filtering IDs. Active-only reference populations, staged/historical high-score distractors, lexical statistics, graph hidden endpoints, long readers, replacement/cancel/GC, late/ambiguous writes, coordinator crash and restart. Choose proven topology; any failed required mode blocks acceptance. Validate candidate topology; final principal gate follows integrated modularity probe. |
| S07.8 | C | Execute the five modularity probes in [graph engineering](10-ARCADEDB.md): independent collection-level producers, composite composition with dependency/publication boundaries, independent enrichment, typed cross-store access and independent consumers. Measure bounded access, graph granularity and storage/query costs. Verify registry collisions/version changes, authorization, retries and producer substitution/removal. Principal review of S07.4–8; record selected physical topology, narrow service request/result/error schemas, concrete candidate schema/query scripts, limitations, migration implications and consumer compatibility. Freeze only the narrow proven contracts. No production schema based on an unexecuted diagram. If a probe fails, correct the candidate and repeat affected isolation/compatibility checks before production knowledge schemas. |
| S07.9 | C | Implement real collection creation and durable provisioning of both verified namespaces, owner metadata/sensitivity, atomic intent/enqueue, partial failure/retry/quarantine. Real Activity and collection state. |
| S07.10 | C | Collection withdrawal/deletion, immediate revocation, publication fence and durable cleanup, restart/duplicate/partial cleanup. No resurrection or content leak. |
| S07.11 | C | Safe catalog metadata, owner/admin preview, explicit user/team grants and revocation. No implicit admin content access. Grant/outbox atomic, authorized replay, stale session/SSE, restart. |
| S07.12 | H | Real request/approve/deny/withdraw workflow through the same grant and notification authority; ordinary/admin browser journeys. Complete collection and access acceptance. |

References: [knowledge model](02-KNOWLEDGE-MODEL.md), [graph engineering](10-ARCADEDB.md), [storage](03-STORAGE.md), [access](06-KNOWLEDGE-ACCESS.md), [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md); R01/R02/R03/R05/R06/R10/R14 and applicable A01. Full advanced analytical operations remain at their consumers; the initial heterogeneous storage/graph proof is mandatory now.

## S08 — Real DOCX and PDF knowledge

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S08.1 | C | Select and verify blob backend behind interface using namespace/seal and DOCX/PDF format evidence: streaming/checksum, interrupted upload, isolation, immutability, retention, recovery/restore. Compare managed filesystem and proportionate self-hosted options. |
| S08.2 | C | Implement the proven common identity/type/representation/evidence schema, persistent global installed capability/version registry and collection-scoped, idempotent physical schema materialization only when needed. Register reviewed built-in DOCX/PDF contributions; validate namespaced contracts, versions, collisions, compatible operations, disablement and additive registration with existing publications/readers; incompatible migration is blocked until supported and verified. Separate registered, enabled, compatible and ready-for-new-run states. Admin sees and governs actual available capabilities; no general package marketplace/installer. Verify that registration introduces no collection-wide required structure. |
| S08.3 | C | Implement shared organization, bounded upload/staging, typed writes and logical-ref resolver using the proven adapters, schema and blob interface. Plan/create/reuse compatible groupings through authorized operations without requiring manual KU setup; confirm conflicts and material changes. Pin run inputs/config, stable IDs/effects and attempt-scoped staged reads of explicitly declared eligible handles; preflight may inspect quarantined verified source descriptors without creating visible knowledge. validate ownership, type, evidence, dependency and quotas. Reconcile identical retries, reject conflicting reuse, incompatible or unauthorized writes; define pending organization visibility and atomic create/reuse on publication. Only internal technical tests until actual publication in S08.7; do not expose an apparently usable import that cannot publish. |
| S08.4 | C | DOCX ingestor chosen by user at collection level or compatible contextual target: actual plugin settings and staged typed structure through S08.3, OOXML part/element and paragraph/table/cell locators, hierarchy, ordering, spans/merged cells, headers/footers as applicable, explicit references and parse coverage. Validate original checksum and immutable source/representation. |
| S08.5 | C | Independent PDF ingestor into the collection, reusing a compatible KU or creating compatible organization through the same shared contract: native text and geometry, pages, reading order, table/layout extraction, scanned and mixed page OCR with precise page/bbox and coverage. Preserve original bytes; ambiguous extraction labeled, no fabricated structure. |
| S08.6 | C | Actual search-generation builder for both producers: structured search passages, exact metadata/identifiers, lexical analyzer, dense/sparse profiles and index entries, versioned configs, durable batched model calls through Gateway. Keep source/representation/index separate; no mandatory embeddings for every object. Use verified index and seal topology. |
| S08.7 | C | Validate membership/seal and atomically select published generations with current grant/fence/base head/outbox. First standard DOCX and PDF readers, exact source and parsed structure/evidence navigation independent of producer. Expose actual collection-level ingestion selector with per-capability UI and optional contextual target only once publication works; empty collection import needs no manual KU. Implement actual plan/confirmation, authorized selection and errors, and explicit manual organization where supported. Owner uses actual imported files. |
| S08.8 | C | Replacement/withdrawal, duplicate confirmation, old active view until sealed switch, historical locator or honest tombstone, cleanup/pins, dependency invalidation, concurrent replace/cancel and failure recovery. |
| S08.9 | C | Independent batch publication and actual Activity with legal pause/resume/cancel/retry, truthful counters/unknown ETA, restart/reconnect. Combine S06 effect conformance and real ingestion. Independent batch evidence here; small complete-package composition is exercised in S09.8. |

References: [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md), docs 02–07/10/11, R01/R02/R05/R07, A03/A04/A05/A07/A11 applicable subsets. Two independent built-in ingestors use core contracts; no parser hardwired into upload API and no producer module required by standard reader. Source-faithful structure, interpretation and derived projections have independent compatibility, evidence and publication contracts. Unsupported extraction or degraded OCR remains explicit, not a silent success.

## S09 — Full Knowledge Access Engine (MS1)

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S09.1 | H | Authorized standard library/reader, exact revision and representation inspection, ordered enumerate, evidence navigation and exact/metadata/BM25 search with verified scope and coverage. Shared API for user and agents. |
| S09.2 | C | Dense and learned-sparse retrieval over published compatible profile generations; actual query encoding through Gateway, RU/EN and mixed identifiers, per-mode search isolation. Validate dimensions, vocabulary, metrics and query/document prefixes. |
| S09.3 | C | Configurable hybrid/fusion across lexical, dense and sparse legs; bounded reranking with verified model contract, score provenance, per-leg candidate/latency budgets and truthful degraded modes. Native ArcadeDB fusion where proven; specific fallback only on measured gap. |
| S09.4 | C | Typed explicit intra-/cross-object links using the initial supported contracts, source-declared reference resolution, missing/ambiguous unresolved, representation dependencies and replacement invalidation. Bounded native graph traversal/expansion integrated with discovery, accessible list and graphical neighborhood, edge metadata/evidence inspector. Demonstrate navigation from hit to source and related knowledge. |
| S09.5 | C | After DOCX/PDF are working, first prove the narrow R03/R10 analytical generation write/seal/restore and exact-read prerequisites using S07 evidence, then implement a small independent typed-input capability (CSV or another actual suitable source chosen from S07 evidence), registered schema and immutable analytical generation in ClickHouse. Real user-selectable ingest, explicit field types/key/null policy and exact member locator; stage only until the authorized reader and limited Data API are integrated in S09.6. Prove collection mixing and typed cross-store logical refs with no document-parser dependency. This is a limited cross-store reference vertical, not full analytics. |
| S09.6 | C | Implement the minimum actual Data API and compatible standard reader needed by the first independent consumer; expose the end-to-end typed-input feature only after validated publication and authorized read work: describe schema, bounded read/filter/project, exact count and supported aggregate over authorized immutable asset generations, explicit precision/null/resource semantics and evidence. Verify against independent expected results, denial, replacement and query limits. Full joins/advanced operations remain at their owning stage. |
| S09.7 | C | Real separately selectable enrichment capability over published heterogeneous inputs. Use exact declared references or explicitly configured typed matching as the first bounded algorithm over a narrow compatible input-provider interface, not a parser-specific callback; create typed evidence-bearing relationships and a compatible derived output without reingestion. User selects scope/settings; ambiguous candidates stay explicitly unresolved or enter real scoped review with durable decision. Implement only the review actions actually exposed; no fake approval. Verify incremental recompute, dependency invalidation, idempotency, job controls, no unrelated source mutation and actual graph-to-data/evidence navigation. |
| S09.8 | C | Real small composite ingestion capability using already working modules, with user-selected heterogeneous roles, optional/required inputs, proposed grouping and explicit publication units. Compose eligible staged dependencies and the compatible enrichment module through common services; private staged access is by declared input handles and exact bounded operations, never ordinary search. Do not copy parser logic or create a separate writer. validate complete-package vs independent/optional-failure behavior, cancel/restart/replay and no exposure of incomplete output. No universal wizard, new parser family or general workflow engine; actual plugin-owned UI and core confirmation. |
| S09.9 | H | Full initial retrieval acceptance: independently labeled DOCX/PDF RU/EN corpus with exact IDs, morphology, cross-language, structure, contradictions, absent facts and related-document queries. Compare individual legs, hybrid strategies, reranker and graph-assisted retrieval; report recall@k/MRR/nDCG, scope/leakage, latency/cost, profile/model versions, coverage, evidence and degraded-mode behavior. Verify current authorization/replacement/rebuild/restart. Independently authored consumer using only actual shared discovery/read/traverse/compute/evidence interfaces resolves mixed published knowledge and works after producer disablement. Complete real simple/composite import and independent enrichment interoperability tests. Owner-approved quality criteria before comparison; owner checks actual mixed collection workflows. |

References: [access contract](06-KNOWLEDGE-ACCESS.md), [graph research](10-ARCADEDB.md), [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md); R01/R02/R05/R06/R07 and A03/A04/A07/A09/A10/A11 applicable subsets; R03/R10 for exposed exact operations. The limited real typed-input and exact-operation vertical is brought forward to prove the shared architecture before first-agent acceptance; DOCX/PDF remain the first source adapters. Full initial retrieval families are required; not every object needs a vector and not every query uses all legs. No unconditional downgrade to lexical-only milestone. Failed required capability blocks MS1/MS2 until resolved or explicitly changed by owner.

## S10 — Initial product agent services

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S10.1 | C | Persistent Tool Registry and actual authorized core read/search/enumerate/traverse/compatible exact compute/evidence tools with policy/versions, allowed egress and admin controls as applicable. No arbitrary SQL, web proxy or uploaded code execution. Define engine-independent tool operation schemas against actual services; validate adapter compatibility in S10.2 before freezing any engine-specific interface. |
| S10.2 | C | Select leading engine via focused R15-A spike against actual service/tool contracts: license/version, tool schema, bounded Q&A and failure behavior; alternatives only on failed requirement. Resolve interface compatibility before freezing consumer schema. |
| S10.3 | C | Implement bounded working-space/session/run ownership, quotas, lineage, TTL, cleanup and current authorization, using actual initial Knowledge Assistant needs and selected engine. |
| S10.4 | C | Integrate actual initial agent plugin runtime with one durable job authority, Gateway and governed tools, stable invocation/effect IDs, version pins, checkpoint/receipt/job reconciliation. Engine does not own security, admission or job status. |
| S10.5 | C | R15-A conformance: actual authorized local/permitted cloud compatibility, malformed tools, budgets, cancellation, stale worker/concurrent resume, crashes, broker loss, replay, revocation, uncertainty and durable evidence/results. Record runtime-specific evidence here; final UI/replay/actual workload acceptance at S11. No premature full R15-A, full R15-B or advanced SDK acceptance. |

References: [platform acceptance](execution/PLATFORM-ACCEPTANCE.md), [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md); [agent runtime](19-AGENT-RUNTIME.md), docs 05/06/07/08; R15-A, applicable A02/A06/A12/A15. The first actual plugin is the consumer, not a generic runtime framework built in isolation.

## S11 — First useful knowledge agent (MS2)

| Task | Complexity | Outcome and acceptance |
|---|---|---|
| S11.1 | H | Actual Apps capability selection → initial Knowledge Assistant plugin UI, user-selected authorized collection scope, compact capability discovery, input, start/run and confirmed status. Use independent queries for selected collections; if one-collection UI is initially proposed, obtain explicit owner approval without changing shared contracts. Plugin owns chat layout/settings, no universal agent form. Expose completed answers only after persisted evidence/results and authorized reopening in S11.2; until then the feature remains internal or visibly unavailable, never a simulated conversation. |
| S11.2 | C | Persist answers and evidence/coverage, citation resolution and source companion while conversation survives switching. Current authorization, strictest lineage, replacement/tombstone and non-entailment distinctions. |
| S11.3 | C | Reopen/reconnect durable sessions, cancel/close distinction, quotas/retention, current revocation and mixed workload admission. Complete applicable R15-A/execution conformance/A05/A06 tests on actual runtime. |
| S11.4 | H | Evaluate against independently predeclared mixed-knowledge facts, explicit links, conflicts, absent answers, supported RU/EN profiles and citations. Require a real graph-assisted journey to a typed external member and an exact calculation via Data API with resolved evidence; exercise new compatible contribution discovery without agent code change. Separate retrieval, evidence integrity, semantic support and model quality; record actual thresholds, costs and failures. Owner uses real app; accept only declared capabilities, not pilot readiness. |

References: docs 05/06/08/09/13/19; R15-A, A07/A12/A14/A15 subsets. No generic chatbot success claim or broad format/semantic guarantee.

## S12–S14 — Prove the platform beyond the first chat

These are ordered feature groups, not fully planned implementation tasks. At S11 acceptance, decompose the next group with actual code/evidence.

| Next group | Complexity | Required outcomes |
|---|---|---|
| S12.1 | H | Extend producer/consumer interoperability beyond the already independent DOCX/PDF ingestion: prove compatibility with additional version/producer, disable/uninstall, retained standard access and schema evolution. Markdown may be a later compatible source, not a prerequisite. |
| S12.2 | C | Expand independent enrichment beyond the first deterministic compatibility/reference capability: candidate discovery, statistical/model methods, evidence-bearing hypotheses, grouped review/rejection, bounded costs and incremental dependency invalidation across independently registered types. |
| S12.3 | C | Extend the proven typed analytical capability to additional independent contracts and source families; verify type/schema evolution, exact operations, source addressing, storage placement and reader interoperability. |
| S12.4 | C | Extend heterogeneous cross-KU relationships and compatible agent/application use of linked exact data across additional contracts; prove independent consumers and absence of producer-specific assumptions. |
| S13.1 | C | Extend structured representation contracts for complex addressable structures, logical/physical mapping, contextual scope, independently versioned interpretation and typed projections. Implement compatible readers and review through real capability consumers. Verify fidelity including fragmented/merged regions and precise member locators wherever applicable. |
| S13.2 | C | Extend data operations, explicit joins/cardinality, exact decimal/distinct/quantile/null semantics, additional formats/code/terminology as needed. Expand retrieval and graph/enrichment quality. |
| S13.3 | H | Extend the verified composite capability to additional independently authored packages; broad authoring SDK only after R07; verify package atomicity, config/type compatibility, plugin removal/migration, heterogeneous integration including authorized private corpus and unrelated domains. |
| S14.1 | C | Advanced agent plugins, branching/parallel/HITL, nested budgets and analytical tasks under R15-B/A15. |
| S14.2 | C | Full security/restore quarantine, deletion/retention, RPO/RTO, resource/performance/load, license and release hardening; complete remaining R01–R15/A01–A15 with actual pilot evidence. |

S07 proves shared modularity before production schema; S09 proves it in actual features before MS2. S12/S13 expand this foundation rather than introduce it for the first time. R07/R13/A10/A11 plus scoped R03/R05/R10/A09 for S12. R03/R04/R05/R06/R07/R10/R13/A03/A04/A08/A09/A10/A11 for S13. R14/A13 and R15-B/A15, full R/A and release gates for S14. Full cross-collection selection and independent queries (A12) before exposing that capability; no cross-collection persisted graph or arbitrary joins.

## Binding obligations and decision points

- PostgreSQL controls identity, publication head, jobs, durable effects/reservations; ArcadeDB owns per-collection graph/native search; ClickHouse analytical values; blob service immutable bytes and large canonical payloads. Both namespaces required for readiness. Blob backend selection follows proven namespace/seal and source-format requirements. No alternate authority or temporary direct inference.
- Preserve verified sealed publication, active-only search population for each exposed mode, precise versioned evidence, current authorization, confidentiality and dependency membership. No complete logical target schema up front. Contrasting structures and subject domains are substitution checks, not a prescribed taxonomy or a mandate for every physical implementation before first value.
- All [platform acceptance](execution/PLATFORM-ACCEPTANCE.md), [knowledge acceptance](execution/KNOWLEDGE-ACCEPTANCE.md), [R/A gates](11-RESEARCH-ACCEPTANCE.md) and applicable independent principal checks remain binding. Evidence is per tested capability. Full advanced formats, compatibility, analytics, backup/restore and orchestration evidence remain required at their owning group.
- Identity decision: username/password, optional contact email, single-use admin-assigned invitations with optional login binding, manual delivery without mandatory SMTP. DOCX/PDF and full search scope are settled. Remaining choices at their first schema/behavior boundary: identity normalization/expiry/recovery mechanisms (S01.3); catalog/sensitivity and mutation policy (S07.9–12); KU organization/default precedence and capability registry policy (S08.2–3); measured resource/retrieval comparison criteria before S07.5–6 and S09.9; initial agent scope (S11.1, multi-collection independent queries by default). Technical details need evidence, not owner guesses.

At activation check actual preceding evidence and service contracts, not only stage completion labels. Distinguish an owner choice (policy, visible behavior, material trade-off) from an engineering choice (implementation selected against measured criteria). No requirement to settle every later open numeric default in S00. The proposed narrow typed-input vertical after DOCX/PDF and before MS2 is an explicit sequencing decision (D49); approval of this consolidation confirms it. If an earlier technical prerequisite is absent, mark the affected task BLOCKED and resolve it in the current sequence; do not silently substitute, widen scope or declare an unimplemented path accepted.
