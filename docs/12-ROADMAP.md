# Implementation roadmap

[G000 is accepted](execution/INDEX.md). The [owner decision](../decisions/ADR-0001-G000-OWNER-DECISION.md) approves the research scope and Phase 1 direction. The [research dependency table](execution/G000-DECISION-PACKET.md#prioritized-dependency-order) identifies unresolved gates for the next planning session.

## Phase 0 — engineering decisions and risk spikes
Use the [execution ledger](execution/INDEX.md) and [dependency graph](execution/PHASE-0-1-DEPENDENCIES.md) for current scope and order. G001/G002 established the managed stack. G003 is closed as bounded research. G005–G010, G019 and G020 are evidence gates. A reproducible negative result can complete research and block dependent functionality.

## Phase 1 — working application foundation
[ADR-0004](../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md) puts actual identity and model administration first. G004 creates the minimal production shell, G019/G023 establish PostgreSQL access and migrations, G009 resolves security prerequisites, G011/G018 deliver actual identity and administration, and G014/G024 establish persistent model configuration, credentials and explicit seed transition. G008 precedes the shared G016 admitted provider path. G021 demonstrates real authorized operation verification and closes the [functional foundation](execution/FOUNDATION-ACCEPTANCE.md). G017 owns job state/recovery and events, G022 applies its fences to the same Gateway before job calls, and G015 verifies the synthetic durable job vertical. G012/G013 own collection lifecycle and grants. G025 owns the later Tool Registry.

## Phase 2 — kernel + first document vertical
Before persistent control-plane schema/migration implementation, complete G019's evaluation of established PostgreSQL access and migration tooling, including SQLAlchemy Core/ORM and Alembic. Before ingestion requires persistent blob storage, complete G020's backend decision. Then implement storage adapters, identifiers, type registry, manifests, publication, jobs/checkpoints, evidence and SDK with one reference document ingestor (e.g. Markdown plus DOCX or PDF). KU, uploads, actual viewer, exact and lexical search, structural enumeration, source evidence and review. Dense/sparse as profile-driven next increment after verified ArcadeDB gates; test tiny agent access client early. Independent second ingestor tests same KU and plugin removal. Exit A03/A04/A05/A07/A11, relevant R01/R02/R05/R07. No direct DB API to plugins.

## Phase 3 — structured data and report verticals
ClickHouse typed DataAsset, descriptors, safe query API and large grid; source row/column evidence. Report layout canonical contract, fragment and semantic mapping, observations, table viewer/review with supplied fixture and other cases; add composite document+dataset+report workflow. Demonstrate exact analytic query and report comparison with provenance, not mandatory arbitrary code. Exit A08/A09 and R03/R04/R10. Ship baseline before supporting every input format.

## Phase 4 — connected corpus
Term hierarchy, static code extraction, intra-document and cross-artifact enrichment, incremental invalidation, review groups, graph neighborhood viewer, composite wizard. Test real heterogeneous materials from unrelated domains where authorized. Uploaded source code remains non-executable. Multilingual evaluation/refinement and profile migration. Exit A10, R06/R13, A07 multilingual.

## Phase 5 — agent and pilot
After the required R15 decision and G022/G025 contracts, deliver the published agent plugin registry and common runtime, explicit scopes, knowledge operations, calculation evidence, streaming/reconnect, working files/quotas, model/tool policy, bounded research. Basic Q&A and analytical investigation configurations first; advanced agents and generated Python later. Full acceptance, security, failure injection, backup/restore, operational documentation and performance baseline. Exit A12/A13 and all remaining tests. Pilot only when blockers explicitly resolved or accepted as reduced capabilities that do not violate invariants.

## Delivery practice
For user-facing slices, establish the objective and service contracts, obtain product and UX input where consequential, deliver the real API and UI together, and independently review workflow, failure states and security. Technical research has its own evidence gates. Commit reviewed increments with reproducible tests, decisions, migration and handoff evidence.

## Delivery refinement (v0.3)
Use [14-DELIVERY-WORKFLOW.md](14-DELIVERY-WORKFLOW.md) for bounded goals and [13-UI-STANDARD.md](13-UI-STANDARD.md) for the initial design-system goal and UI acceptance. Owner review of visual direction precedes widespread UI rollout.

Use [model routing](15-MODEL-ROUTING.md) across phases. The [deferred G003 requirements](execution/reviews/G003/CLOSURE.md) name owning verticals and the evidence expected at refinement.

## Real-corpus testing throughout delivery
At environment setup verify private corpus availability and Git exclusion. At each applicable vertical increment, exercise representative real artifacts as well as portable synthetic fixtures, including later end-to-end agent and UI workflows. Keep real-study test runs isolated from user preview data and routine CI. Follow docs/18-PRIVATE-TEST-CORPUS.md; no domain-specific assumptions may leak into the platform kernel.

## Agent runtime research dependency
Phase 0/2: bounded R15 spike and ADR before freezing agent plugin/runtime contracts; early reference client exercises Knowledge Access. Phase 5: integrate selected engine, reference Q&A and analytical investigator; A15 mandatory before pilot. Advanced adaptive harness optional later. No need to delay unrelated Phase 1 work. See [19-AGENT-RUNTIME.md](19-AGENT-RUNTIME.md).
