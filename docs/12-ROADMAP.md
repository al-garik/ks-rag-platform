# Implementation roadmap

[G000 is accepted](execution/INDEX.md). The [owner decision](../decisions/ADR-0001-G000-OWNER-DECISION.md) approves the research scope and Phase 1 direction. The [research dependency table](execution/G000-DECISION-PACKET.md#prioritized-dependency-order) identifies unresolved gates for the next planning session.

## Phase 0 — engineering decisions and risk spikes
The accepted initial decomposition is recorded in [the execution ledger](execution/INDEX.md), [dependency graph](execution/PHASE-0-1-DEPENDENCIES.md) and [planning decision](execution/PHASE-0-1-PLAN-DECISION.md). G001 makes only environment/runtime decisions needed for G002 and initial research. G002 establishes one managed app and fixed-port owner preview; G003 evaluates candidate UI components and patterns inside it; G004 creates the production Design System and shell, subject to owner visual approval before broad screen work. G005–G010 are bounded research goals with reproducible experiments and explicit negative-result acceptance. Research execution can succeed while disproving a hypothesis; only supported outcomes gate the capability that depends on them. Do not repeat G000 or freeze later technology contracts early.

## Phase 1 — working application foundation
G011 implements real identity and sessions; G018 provides actual administrative UI for invitations, accounts, activation/disabling, platform roles, teams and membership. G016 is the sole Model Gateway/admission/provider-effect owner. G017 is the sole durable Job Manager/recovery and authorized event/outbox/SSE owner. G012 implements collection lifecycle domain behavior on G017; G013 implements safe catalog, requests and collection-specific grants using G018 identities and G017 events. G014 consumes G016 for registry health; G015 extends G017 for the first synthetic job vertical and consumes G016 for capacity/effects. G007/G008 select the evidence-backed queue and define research gates; they do not implement production services. Screen work requires the accepted G004 shell and owner approval of its running visual direction. Knowledge screens use explicit dev-only mocks, not false production functionality. Phase 1 exits against the goal-specific applicable acceptance slices, not by implying later contracts are complete.

## Phase 2 — kernel + first document vertical
Before persistent control-plane schema/migration implementation, complete G019's evaluation of established PostgreSQL access and migration tooling, including SQLAlchemy Core/ORM and Alembic. Before ingestion requires persistent blob storage, complete G020's backend decision. Then implement storage adapters, identifiers, type registry, manifests, publication, jobs/checkpoints, evidence and SDK with one reference document ingestor (e.g. Markdown plus DOCX or PDF). KU, uploads, actual viewer, exact and lexical search, structural enumeration, source evidence and review. Dense/sparse as profile-driven next increment after verified ArcadeDB gates; test tiny agent access client early. Independent second ingestor tests same KU and plugin removal. Exit A03/A04/A05/A07/A11, relevant R01/R02/R05/R07. No direct DB API to plugins.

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

G001 establishes only decisions necessary for G002, including fixed-port/runtime ownership inputs (17); G002 implements the managed environment, hot reload and browser preview. G014's registry uses G016 for health effects. Use model routing (15) across all phases. Route critical Sol reviews through configured `principal_reviewer`; ordinary work uses existing global agents.

## Real-corpus testing throughout delivery
At environment setup verify private corpus availability and Git exclusion. At each applicable vertical increment, exercise representative real artifacts as well as portable synthetic fixtures, including later end-to-end agent and UI workflows. Keep real-study test runs isolated from user preview data and routine CI. Follow docs/18-PRIVATE-TEST-CORPUS.md; no domain-specific assumptions may leak into the platform kernel.

## Agent runtime research dependency
Phase 0/2: bounded R15 spike and ADR before freezing agent plugin/runtime contracts; early reference client exercises Knowledge Access. Phase 5: integrate selected engine, reference Q&A and analytical investigator; A15 mandatory before pilot. Advanced adaptive harness optional later. No need to delay unrelated Phase 1 work. See [19-AGENT-RUNTIME.md](19-AGENT-RUNTIME.md).
