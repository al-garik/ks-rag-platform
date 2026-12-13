# Engineering instructions for Codex

## Product and task understanding

Use English for project communication, code, ADRs and plans. Follow global engineering policy, installed Superpowers skills and the project delivery workflow (docs/14-DELIVERY-WORKFLOW.md). Read docs/PRODUCT-CONTEXT.md, FOUNDATION.md, docs/DECISIONS.md, docs/execution/INDEX.md, the selected goal and applicable ADRs/contracts before substantial work. Initial architecture planning also requires README and the founding documents. Load detail progressively; routine delegates may inherit focused references and conclusions.

Confirm the original user/system objective, relevant contracts, core/extension responsibilities, dependencies, scope, failure cases and observable acceptance before substantial changes. Apply ADR-0005 and the corpus substitution check: the platform is domain-independent; the clinical study is one validation corpus only. Preserve rich typed knowledge and interoperability across organization/ingestion, enrichment and utilization. Do not redefine the product to fit a particular corpus, tool or implementation.

## Collaborative application architecture

For consequential product, shared architecture or user-facing changes, establish alignment between the relevant Product, System and UX Architects before dependent implementation. When a change affects the overall application environment, role-aware UX or core/plugin integration, involve all three. Use the same concrete user journeys and product objectives. The coordinator reconciles findings into integrated designs, responsibilities, dependencies and acceptance criteria; resolve material contradictions or obtain an owner decision before proceeding. Consult Knowledge and Plugin Engineers for their specific contracts. Do not require multi-architect review for routine local changes.

Treat UX and system architecture as mutually dependent. Review goal decomposition against the original intended outcome, not merely technical feasibility or a valid dependency graph. Do not silently narrow a goal until its product purpose is lost. Preserve accepted decisions; request focused principal review and owner approval for consequential unresolved changes.

## User experience and vertical delivery

Follow docs/09-UX.md and docs/13-UI-STANDARD.md. Build a coherent Knowledge Workbench, not independent website pages: shared application context, role-aware navigation, task-owned workspaces, appropriate panels, functional status and context continuity. Full viewport does not mean stretching all content. Preserve distinct core and plugin experiences; no compulsory chat, wizard or universal layout.

Before broad implementation, agree on the relevant product interaction and visual direction, including representative compositions where necessary. Respect the owner design gate. Isolated design-time references and synthetic role/data scenarios may support approved design work; they are not production authentication, authorization or functional evidence. Do not revive rejected comprehensive mocks. Implement shared UI infrastructure when justified by agreed workflows, rather than inventing it separately in every feature or building speculative frameworks.

Deliver actual integrated frontend/backend workflows. Verify applicable rendered behavior, keyboard, accessibility, localization, themes, responsive layouts and large/ultrawide composition independently before acceptance. Use owner-accessible preview URLs. Technical PASS, design approval and functional acceptance are distinct; none substitutes for the others.

## Incremental delivery
Design shared identities, contracts, graph semantics and storage boundaries for heterogeneous knowledge, not the first format. Implement only justified capabilities. The coordinator and System Architect distinguish invariants, immediate prerequisites and deferred capabilities. Every goal names the nearest product milestone, an observable outcome or demonstrated blocking uncertainty, and explicit non-scope. Use targeted evidence; do not repeat settled research or broad alignment reviews. Stop on material unresolved decisions or unbounded scope. Keep the existing authorities and gates; do not create temporary bypasses. See docs/12-ROADMAP.md and ADR-0006.

## Project team and execution

Default to the project roles in .codex/agents/ and docs/15-MODEL-ROUTING.md. Preserve global policy, skills, provider configuration and global roles; use global delegates only as justified exceptions, with explicit project context and a recorded reason. Use configured model aliases and effort settings; do not silently override them. Normal primary coordination uses Luna medium; select primary models explicitly for the task. Use the smallest relevant team.

Brief delegates with the objective, AGENTS.md, product context, goal and applicable contract paths. The coordinator owns reconciliation, integration, acceptance and delivery. Do not spawn further delegates without authorization. Separate implementation/design authorship from independent acceptance. Test Runner executes prescribed checks; Quality Engineer judges engineering adequacy, UX Architect reviews rendered UX in a separate context, Principal Reviewer handles designated critical gates. An unavailable mandatory principal gate remains BLOCKED.

Keep one bounded outcome per fresh primary session; resume only an interrupted same goal. Follow the execution ledger, dependency graph, accepted ADRs and approved implementation plan. Verify baseline and working-tree state. Keep changes scoped, record actual commands, results, blockers, decisions and integrated commits. Commit reviewed work and integrate only after required checks and approvals; push only when authorized. Preserve unrelated owner changes. Do not equate CLI goal completion or a passing build with acceptance.

## Technical and environment safeguards

Preserve founding invariants, current authorization, storage and service ownership, sealed publication, search isolation, evidence identity, admission, durable effects and recovery as applicable. Verify pinned ArcadeDB capabilities per docs/10-ARCADEDB.md before adapter implementation. Validate versions, licenses and free-edition features; use reproducible research, failure tests and ADRs for unresolved contracts. Treat uploaded sources as untrusted, non-executable data.

Read docs/16-TEST-ENDPOINTS.md before endpoint tests; never read or print secret values into model context. Product registry is independent of Codex provider configuration. Follow docs/17-DEV-ENVIRONMENT.md: reproducible setup, hot reload, fixed agreed ports, isolated test resources and one managed live preview. Verify listener and process ownership; stop only stale project-owned processes. Never kill unrelated processes or silently allocate alternative ports. A reachable HTTP endpoint alone does not establish managed ownership. Keep the owner preview running after UI delivery.

## Private test corpus

Follow docs/18-PRIVATE-TEST-CORPUS.md. Use test-corpus/ for applicable research and verification; discover actual structure locally without assuming formats, schemas, names or completeness. Keep originals read-only and never execute uploaded code. Keep test-corpus/ and test-corpus-results/ local, excluded from Git and packaging; never force-add, commit or push private materials or derivatives. Treat them as Confidential by default.

Codex and configured engineering delegates may inspect bounded necessary excerpts, representative rows, metadata, code and screenshots, including through configured cloud engineering models, under doc 18. Prefer deterministic local inspection; minimize and redact unnecessary sensitive data. No bulk uploads, external search/MCP disclosure or arbitrary external services. Report only disclosure-safe summaries. Confidential product runtime processing remains local-endpoint-only; engineering access is not a runtime exception. Synthetic fixtures remain mandatory for portable regression tests. Verify staged paths and content. Missing private data blocks only dependent tests; never claim unrun tests passed.

## Product agent runtime

Read docs/19-AGENT-RUNTIME.md before agent SDK or runtime design. Reuse validated orchestration components; LangGraph is provisional, not mandatory. All model/tool/file calls remain behind platform gateways; no hosted telemetry or unbounded harness defaults. Run R15 and record the applicable decision before freezing contracts. Product agents are distinct from Codex engineering roles.

## Communication with owner

The owner is not technical expert and the app we are building is very complex to him. Owner has mainly only ideas, but not fully understand techincal details of implementation. Talk to owner with simple language, providing explanaitions with less-technical lang as for dumb user.
