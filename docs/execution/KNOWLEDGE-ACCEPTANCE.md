# Implementation acceptance — knowledge and agent integration

Technical requirements for the [roadmap](../12-ROADMAP.md), [graph and retrieval research](../10-ARCADEDB.md), and [R/A gates](../11-RESEARCH-ACCEPTANCE.md). Read only the applicable section. The roadmap alone owns sequencing. [Engineering workflow](../14-DELIVERY-WORKFLOW.md) owns task activation. Actual independent review and required failure cases remain mandatory. No untested retrieval leg is considered verified.

## S07.1 — R01 ArcadeDB namespace capability research

- Dependencies: stack baseline candidate; managed environment actual isolated ArcadeDB test service
- Scope: test ArcadeDB 26.12.1 first as the evidence-backed candidate; verify lifecycle and minimum namespace requirements: create/open/drop isolation, introspection, type/edge constraints, retry/ack and restore; license/free edition. Pin the actual image digest and client protocol in R01.
- Research hypothesis: the pinned candidate can safely create, open, isolate and drop per-collection namespaces with reliable readiness and recovery.
- Reproducible experiment: use two sessions against the managed environment isolated service; execute create/open/drop, duplicate, partial batch/ack, forced restart, ambiguous outcome, restore and index-readiness cases while recording exact image digest, protocol, commands and observations.
- Expected observations / decision criteria: report supported behavior per capability. Any failed namespace prerequisite rejects the candidate or narrows the claim and blocks collection lifecycle; a reproduced disproof is accepted R01 research.
- Excludes: graph SDK freeze, ready search, publication design implementation.
- Deliverables: pinned reproducible experiment, commands, results, limitations, and decision recommendation.
- Acceptance: success, duplicate, partial failure, cleanup/retry and restore cases have explicit results. Only this narrow result gates collection lifecycle.
- Independent review: Quality Engineer; Principal Reviewer for critical storage/fencing concern. See [model routing](../15-MODEL-ROUTING.md).
- Resources: isolated test DB/volume and synthetic data; clean only goal-owned resources.
- Integration: reviewed evidence/ADR; failure blocks collection lifecycle, not auth or UI.

## S07.2 — Narrow R03/R10 analytical namespace research

- Dependencies: stack baseline service candidate; managed environment isolated ClickHouse service/test resources
- Scope: test the evidence-reviewed ClickHouse v26.11.16.15-stable candidate and compare a supported LTS option as required by R03; verify namespace lifecycle and a safe parameterized readiness probe only.
- Research hypothesis: the selected edition can create, inspect, probe and clean isolated collection namespaces without false-ready results.
- Reproducible experiment: record image digest/license and run create/open/drop, duplicate, retry, partial rollback/quarantine, health and a harmless parameterized query against an isolated synthetic schema; capture commands and cleanup evidence.
- Expected observations / decision criteria: only mark a namespace ready when both backend health and probe succeed; unsafe or unreliable candidate behavior rejects the candidate and blocks collection lifecycle while leaving non-analytical work unblocked.
- Excludes: physical generation layout, reports, typed Data API, query semantics and analytics freeze.
- Deliverables: version/license evidence and reproducible isolated lifecycle/probe results.
- Acceptance: create/open/drop, duplicate, retry, partial rollback/quarantine and health; parameterized harmless probe; no raw SQL exposure.
- Independent review: Quality Engineer; Principal Reviewer for critical cross-store consistency risk. See [model routing](../15-MODEL-ROUTING.md).
- Resources: isolated test namespace and synthetic schema/data.
- Integration: narrow result gates collection lifecycle readiness only.

## S07.3–6 — Heterogeneous graph and full retrieval research

Follow [graph engineering contract](../10-ARCADEDB.md). Before production knowledge schema, deliver real executable pinned schema and query probes for typed vertex/document/regular-edge metadata, relationships and evidence, first-format fidelity, contrasting heterogeneous representation contracts and logical references, exact cross-store resolution and all retrieval modes. Measure graph granularity, scope, generation isolation and actual operation semantics. Mandatory independent principal review of the schema, publication and retrieval safety. No generic chunk-only schema, fixed corpus taxonomy or physical cross-collection edges. Validate substitutions across unrelated domains, source encodings, semantic types and representation capabilities; no domain-specific changes to core identity, authority, publication or operation contracts.

Apply the [bounded retrieval improvement experiment](../10-ARCADEDB.md#bounded-retrieval-improvement-experiment) in S07.4–6. Preserve ArcadeDB-first required proofs. Separate typed relations from optional search associations, measure a small evidence/context selection comparison on top of the working baseline, and assess evaluation-tool reuse under R06. Optional alternatives may be rejected/deferred; no second graph store or GraphRAG pipeline requirement. Before each experiment record scope, resource/run ceiling, stop condition and independent expectations. Report mandatory and optional results separately. Selected projections require S07.7 isolation and S07.8 compatibility evidence before implementation.

## S07.7 — R02 publication and search-isolation research

- Dependencies: ArcadeDB namespace evidence; managed environment isolated services
- Scope: seal/immutability and selected-view experiment: staged distractors, long reader, replacement, cancellation/GC, dependency invalidation, late writer and coordinator crash; all required exact, lexical, dense, sparse, hybrid and reranked modes before exposure.
- Research hypothesis: manifest selection plus a proven store path can make selected generations immutable and scope candidate/ranking populations.
- Reproducible experiment: use active-only exact, lexical, dense, sparse and fusion reference oracles and run staged/historical distractors, pinned readers, replacement, cancellation/GC, invalidation, late writes, ambiguous outcomes and coordinator failure; measure ID leakage, BM25 population and vector candidate isolation separately.
- Expected observations / decision criteria: decide independently for each capability whether evidence supports release, rejects it, or requires another targeted experiment. A reproducible disproof is accepted R02 research; rejected capabilities remain unavailable pending owner decision on material reduction.
- Excludes: implementing the chosen topology, broad retrieval-quality tuning.
- Deliverables: fault harness/evidence, separate capability verdicts, decision record.
- Acceptance: independent oracle proves sealed selection cannot change; assess ID leakage and ranking population separately; explicitly mark failed capability unavailable.
- Independent review: Quality Engineer; mandatory Principal Reviewer for publication/search isolation; owner approval for material capability/coverage reduction. See [model routing](../15-MODEL-ROUTING.md).
- Resources: isolated stores, synthetic candidates, bounded fault injection.
- Integration: result blocks publication and each affected ready-search leg only; does not block auth, shell or namespace provisioning.

## S07.8 — Modular architecture gate

Use the five executable probes in [graph engineering](../10-ARCADEDB.md), against actual isolated pinned stores and candidate service contracts. Required: empty-collection simple and composite ingestion without a mandatory predefined KU tree, typed schema registration/version checks, independently invoked enrichment of published inputs, precise cross-store access and two independent consumers. Compare operation/query plans and costs, prove publication-unit/dependency isolation and substitution/removal, record candidate interfaces, tested limitations and principal verdict. No production schema until all required shared properties pass. Record actual service request/result contracts, concrete schema/query scripts and adapter responsibilities; verify independent module dependency direction and selected topology. Re-run affected seal/isolation checks if topology changes.

## S07.9–10 — Real collection provisioning and lifecycle

- Dependencies: ArcadeDB namespace proof, analytical namespace proof, identity services, Job Manager
- Scope: collection provisioning/deletion domain saga across PostgreSQL, per-collection ArcadeDB and analytical namespace; own collection-specific idempotency, compensation/quarantine and readiness. Bind the lifecycle intent and Job Manager durable enqueue in one PostgreSQL transaction, then use Job Manager for job state, worker recovery and event delivery.
- Excludes: local Job Manager, lifecycle/event/SSE mechanism, ready search, publication generations, ingestion and fake namespace adapters as acceptance.
- Deliverables: persistent collection lifecycle API/UI backed by real services, routed through the shared Job Manager job/event contracts; ready only after both namespaces validate.
- Acceptance: duplicate request, partial multi-store failure, retry, failed health, unauthorized operation, restart; no false-ready collection. A crash cannot separate persisted lifecycle intent from durable enqueue; retry recovers through Job Manager without duplicate operation or competing event path.
- Independent review: Quality Engineer; Principal Reviewer for cross-store ready/recovery invariant; rendered UX Reviewer for the real UI. See [model routing](../15-MODEL-ROUTING.md).
- Resources: pinned local services, isolated namespaces, preview separate from integration data.
- Integration: reviewed API/migration commit before catalog and grants.


### Live workbench integration
All knowledge UI extends the accepted real Workbench under [UI acceptance](UI-ACCEPTANCE.md) and [Workbench patterns](../ui/WORKBENCH-PATTERNS.md). Specialized knowledge views may compose their own appropriate panels and controls; never use geometry, hidden state or a layout kind as an access/type constraint.

Deliver actual create/provision/retry/readiness in the existing application; add Library and collection settings only as real services become available. Follow boards 04/06 and docs 09/13; confirm creation fields, defaults, ordinary edit authority and policy transitions before implementation. No fake KUs, grant workflow or placeholder viewer. Both namespaces and Job Manager authority remain mandatory. Owner review of the real workflow and independent rendered ks_ux_architect review are required.

## S07.11–12 — Safe catalog and collection access workflow

- Dependencies: agreed catalog/grant policy (including the binding [owner self-grant decision](S01.3-OWNER-DECISIONS.md#later-binding-gates) **before implementing collection grants**; still open, and not encoded in identity), applicable identity/authorization/egress denial evidence, identity services, collection lifecycle, Job Manager and people administration. Preserve distinct grant-management and content authority for admin and local repair accounts.
- Scope: safe discoverable catalog fields, in-app request/approval/denial/withdrawal, explicit user/team collection grants, owner/contributor/viewer distinction and revocation; publish access events through Job Manager's single authorized event/outbox/SSE service.
- Excludes: global public sharing, admin break-glass reads, automatic email and content reads through catalog.
- Deliverables: complete first real authentication/collection-access vertical consuming Job Manager events and people administration's actual identities/teams.
- Acceptance: approval, grant and Job Manager event/outbox append share one PostgreSQL transaction; crash/retry proves neither lost grant/notification nor duplicate notification. Verify team and individual grants, direct unauthorized API denial, stale SSE/session denial after revoke, disabled identity losing access and no implicit admin content access through genuine browser flows and failure states. catalog and grants authors access-domain events but does not implement delivery/replay.
- Independent review: Quality Engineer, rendered UX Reviewer; Principal Reviewer for critical authorization finding. See [model routing](../15-MODEL-ROUTING.md).
- Resources: synthetic accounts/content, local browser and single owner preview; screenshots and API evidence.
- Integration: complete only after people administration is usable by admins, Job Manager event authorization/replay is accepted, and independent review passes. execution conformance extends the same Job Manager service without changing catalog and grants's access contract.


### Live workbench integration
Extend the actual Library and admin Collection access views. Follow safe catalog board 04 and collection settings board 06; no protected counts, titles or content without grant. User/admin transitions share real identity and Job Manager events. Verify direct API denial, selective revocation and rendered capability differences. Owner inspects actual workflows on the fixed preview; independent rendered UX review remains required.

## S08.1 — Persistent blob-storage backend decision

- Dependencies: managed environment, ArcadeDB namespace proof, publication and search-isolation proof and analytical namespace proof before blob selection, including S07.8 modularity evidence and applicable ingestion-format/storage requirements settled before backend selection. Do not expand the narrow namespace gates into full analytics research. Any justified removal of these dependencies requires an evidence-backed owner-approved roadmap amendment.
- Scope: before ingestion depends on persistent blob storage, select a proportionate backend behind a stable storage interface. Evaluate a managed filesystem backend on the dedicated host as well as suitable self-hosted object-storage services. Compare required integrity/checksums, streaming and partial upload, immutable publication, cleanup/retention, backup/restore, access isolation, operations/resources, supported versions, licenses and free-edition limits.
- Excludes: implementing ingestion or a storage adapter in this research goal; assuming an additional storage service is required; changing PostgreSQL, ArcadeDB or ClickHouse ownership.
- Deliverables: reproducible comparison, recommendation and ADR recording interface responsibilities, backend, operational constraints, limitations and migration path.
- Acceptance: a supported backend is selected before any ingestion implementation depends on persistent blob storage; the choice meets applicable publication and recovery invariants or identifies a bounded blocked capability. Negative findings and unresolved questions remain explicit.
- Independent review: Quality Engineer; Principal Reviewer only for consequential unresolved storage/integrity risk. See [model routing](../15-MODEL-ROUTING.md).
- Resources: managed environment isolated services and synthetic data; no private corpus or production credentials.
- Integration: reviewed decision commit before persistent ingestion that needs persistent blobs. No unrelated environment changes.

## S06–S11 — Durable execution conformance and real Activity UI

- Dependencies: identity services, collection lifecycle (real job producer for UI acceptance), Job Manager and job-fenced Model Gateway (including provider uncertainty evidence).
- Scope: verify the shared Job Manager and job-fenced Model Gateway effects with a bounded isolated technical workflow/fault harness. Implement or extend actual Activity/job detail UI over real collection lifecycle jobs and later real ingestion. Own only applicable workflow/checkpoint conformance and common job interaction; no dummy user-facing workflow.
- Excludes: separate gateway, admission/reservation, provider effect ledger, job persistence/recovery, notification/SSE transport, production ingestion and agent execution.
- Deliverables: durable execution conformance evidence plus actual Activity/job detail over real job records, legal supported commands, terminal history and authorized reconnect. Synthetic technical jobs exist only in the isolated test harness, never as product actions.
- Acceptance: A05/A06 relevant slices. Demonstrate durable progress and confirmed execution state; waiting with reason for shared model capacity; pause only at safe execution boundaries; resume from durable checkpoint; cancellation and retry without duplicated effects; recovery after worker restart and browser disconnect; an old worker resuming after lease loss is rejected by Job Manager/Model Gateway fencing; provider success before checkpoint commit is recovered from Model Gateway's durable receipt without a duplicate effect; concurrent/stale commands rejected or reconciled; honest ETA range or explicit unknown; persistent terminal outcomes and accessible job history; reconnect and authorized event replay. Fake provider must observe capacity and effect IDs. No false success or ETA.
- Independent review: Quality Engineer, rendered UX Reviewer, Principal Reviewer for critical effect/capacity. See [model routing](../15-MODEL-ROUTING.md).
- Resources: managed environment real PostgreSQL and the queue/wakeup choice selected from durable dispatch proof evidence, fake provider, fixed isolated test slot for synthetic fault/provider cases; actual collection lifecycle product jobs for owner preview. Never offer a fixture job in the live application.
- Integration: reviewed vertical extends Job Manager state/command/event contracts and calls Model Gateway; use the queue/wakeup mechanism selected by durable dispatch evidence, with no duplicate implementation. No claim of production ingestion or agent acceptance. Admin provider effect/admission evidence in S04.5b–d; job-bound isolated effect/fence evidence in S06.1–2; real S07/S08 job UI grows from actual producers, with remaining actual mixed-workload/agent cases at S11. Record subset statuses; no full execution conformance PASS until applicable original evidence. Final acceptance requires a real supported producer; controls appear only for legal supported operations.


### Live workbench integration
Use shared Activity/status patterns from board 09 ultrawide and docs 09/13. Verify actual job records and reconnect on the real application. The original prescribed A05/A06 pause/resume/checkpoint/provider receipt/uncertainty/capacity/fencing tests remain mandatory in the isolated technical harness; do not fake those controls on a producer that cannot support them. Add later producer-specific UX only with actual supported commands. Independent engineering, principal and actual rendered UX gates remain; no synthetic UI showcase.

## S10.1 — Persistent Tool Registry and policy integration

- Dependencies: people administration, PostgreSQL substrate, identity/authorization/egress policy applicable identity/authorization and egress evidence
- Scope and deliverables: Own persistent tool definitions, versioned schema and policy metadata, authorization and permitted egress context, plus real operator controls as applicable. Coordinate runtime compatibility with R15 before freezing agent engine contracts.
- Exclusions: Model endpoints/profiles, provider calls, arbitrary proxies, uploaded code execution and production plugin SDK.
- Acceptance: Publish and disable allowed tools with audit and current authority, deny unauthorized or confidential prohibited tools and expose truthful unavailability. Verify persistence, restart, version pinning, redaction and integration with actual authorized runtime consumers before claiming runtime support.
- Independent review: Quality Engineer, rendered UX Reviewer for admin UI; Principal Reviewer for consequential policy risk. See [model routing](../15-MODEL-ROUTING.md).
- Resources and integration: Later agent prerequisite (MS2). Keep outside early integrated model-verification milestone.

### Live workbench integration
Use approved administration interaction and settings patterns for real operator controls; preserve runtime policy ownership.

Use docs 09/13, extend the actual existing authorized administration, and obtain owner review on the managed preview for consequential UI. No fixture routes or simulated success.

## S08–S09 — Real modular knowledge capabilities

Before exposing ingestion, prove actual registered capability selection, versioned schema contributions, no manual KU requirement for collection-level import, shared typed staging and verified seal/publication, original evidence and standard readers independent of producer. A registered-but-unready capability is explicitly not runnable; no placeholder plugin entry or apparent import success. Source readers use the first shared access subset, not a second API. Verify core/extension dependency direction and absence of direct store/provider access. Before accepting MS1, use real independently selectable DOCX/PDF and one limited independent typed-input capability, exact Data API access, independent enrichment and a small composite capability using the same services. Confirm required/optional roles, organization, publication boundaries, supported capabilities, actual UI and failure/recovery. Validate new compatible contribution discovery, source replacement and producer disablement through a consumer using only the actual shared access interface. Full general SDK, advanced analytics and unrestricted plugin composition are not implied. Applicable R07/A03/A04/A09/A10/A11 remain binding.

For S09.9 and S11.4 include the [R06 evidence coverage discipline](../11-RESEARCH-ACCEPTANCE.md#evidence-coverage-and-bounded-comparison-r06): independent reference assertions and evidence, retrieval-only coverage/relevance, then answer support and exact outcomes separately. Optional context-selection or thematic enrichment is exposed only when selected and verified; it is not a new mandatory algorithm family.

## Private corpus evidence for knowledge and agent gates

Apply [doc 18](../18-PRIVATE-TEST-CORPUS.md) and the roadmap's private corpus obligation. For S07–S09 and S11, select actual relevant local artifacts when the capability under test consumes or interprets knowledge, record separate synthetic and private results with independent oracles, and keep sensitive evidence local. Small controlled synthetic fixtures remain allowed and necessary, including for destructive tests, missing edge cases and portable CI. Missing applicable required real-corpus evidence is BLOCKED/NOT RUN for that check, not an accepted gate; any scoped deferral needs owner approval. Do not require private fixtures for unrelated technical checks or force unsupported formats into a capability.
