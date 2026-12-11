# Implementation roadmap

[G000 is accepted](execution/INDEX.md). The [owner decision](../decisions/ADR-0001-G000-OWNER-DECISION.md) approves the research scope and Phase 1 direction. The [research dependency table](execution/G000-DECISION-PACKET.md#prioritized-dependency-order) identifies unresolved gates for the next planning session.

## Phase 0 — engineering decisions and risk spikes
Set repo conventions, dependencies, licenses, test harness and Compose. Research R01/R02/R03/R04/R08/R09/R11/R12 early; run small tests rather than design all infrastructure. Select backend language (Python/TypeScript/Go evaluation based on SDK, typed contracts, DB drivers, parsers, async workers and maintenance), frontend component system, object storage, auth and queue adapter. Record ADRs. Resolve publication/filtering before freezing read/write SDK. In parallel UX flow sketches and real fixture exploration. Exit: pinned versions, reproducible probes, decisions and known blockers. No obligation to finish all future research before UI foundation.

## Phase 1 — working application foundation
Real user invitation/auth/session, team/roles/grants, catalog and requests, collection provisioning/lifecycle, admin registry of models/tools/plugins, capacity settings and health checks, actual PostgreSQL migrations, UI shell and standard design system. Real job/event minimal lifecycle and reconnection using safe synthetic job, global admission tested via mock endpoint. Knowledge screens use explicit dev-only mocks, not false production functionality. Establish the production Design System and shell with owner visual approval before wider screen implementation. The first working vertical covers real login and sessions, collection provisioning and lifecycle, the safe catalog, and access requests, grants, denial and revocation across separate sessions. Follow with the persistent registry and durable job flow in bounded dependency order. Exit A01/A02/A05/A06 relevant subset/A14. No unnecessary polished mock features delaying real foundation.

## Phase 2 — kernel + first document vertical
Implement storage adapters, identifiers, type registry, manifests, publication, jobs/checkpoints, evidence and SDK with one reference document ingestor (e.g. Markdown plus DOCX or PDF). KU, uploads, actual viewer, exact and lexical search, structural enumeration, source evidence and review. Dense/sparse as profile-driven next increment after verified ArcadeDB gates; test tiny agent access client early. Independent second ingestor tests same KU and plugin removal. Exit A03/A04/A05/A07/A11, relevant R01/R02/R05/R07. No direct DB API to plugins.

## Phase 3 — structured data and report verticals
ClickHouse typed DataAsset, descriptors, safe query API and large grid; source row/column evidence. Report layout canonical contract, fragment and semantic mapping, observations, table viewer/review with supplied fixture and other cases; add composite document+dataset+report workflow. Demonstrate exact analytic query and report comparison with provenance, not mandatory arbitrary code. Exit A08/A09 and R03/R04/R10. Ship baseline before supporting every input format.

## Phase 4 — connected corpus
Term hierarchy, static code extraction, intra-document and cross-artifact enrichment, incremental invalidation, review groups, graph neighborhood viewer, composite wizard. Test real non-clinical and clinical-like materials, no uploaded code execution. Multilingual evaluation/refinement and profile migration. Exit A10, R06/R13, A07 multilingual.

## Phase 5 — agent and pilot
Published agent plugin registry and common runtime, explicit scopes, knowledge operations, calculation evidence, streaming/reconnect, working files/quotas, model/tool policy, bounded research. Basic Q&A and analytical investigation configurations first; advanced agents and generated Python later. Full acceptance, security, failure injection, backup/restore, operational documentation and performance baseline. Exit A12/A13 and all remaining tests. Pilot only when blockers explicitly resolved or accepted as reduced capabilities that do not violate invariants.

## Delivery practice
Every slice includes real API, UI, persistence, auth, negative tests and independent review. Use Superpowers to turn each accepted slice into implementation tasks, not to decide product intent anew. Commit reviewed increments with reproducible tests; document ADRs, migrations, known issues and rollback. Research continues across slices; do not wait until end to test foundational risks. Do not expand scope to HA/multi-tenant SaaS, global ontology, collaborative document editing, untrusted plugin marketplace, arbitrary Python/R runtime or universal format support without separate decision.

## Delivery refinement (v0.3)
Use [14-DELIVERY-WORKFLOW.md](14-DELIVERY-WORKFLOW.md) for bounded goals and [13-UI-STANDARD.md](13-UI-STANDARD.md) for the initial design-system goal and UI acceptance. Owner review of visual direction precedes widespread UI rollout.

Phase 0/G001 establishes fixed port and runtime ownership contract, hot reload, reproducible Compose and browser preview (17). Phase 1 registry includes seed import, secret persistence and health checks (16). Use model routing (15) across all phases. Sol reviews critical invariants; ordinary implementation and review use existing global agents.

## Real-corpus testing throughout delivery
At environment setup verify private corpus availability and Git exclusion. At each applicable vertical increment, exercise representative real artifacts as well as portable synthetic fixtures, including later end-to-end agent and UI workflows. Keep real-study test runs isolated from user preview data and routine CI. Follow docs/18-PRIVATE-TEST-CORPUS.md; no domain-specific assumptions may leak into the platform kernel.

## Agent runtime research dependency
Phase 0/2: bounded R15 spike and ADR before freezing agent plugin/runtime contracts; early reference client exercises Knowledge Access. Phase 5: integrate selected engine, reference Q&A and analytical investigator; A15 mandatory before pilot. Advanced adaptive harness optional later. No need to delay unrelated Phase 1 work. See [19-AGENT-RUNTIME.md](19-AGENT-RUNTIME.md).
