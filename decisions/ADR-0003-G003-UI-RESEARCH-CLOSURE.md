# ADR-0003: Close G003 UI research and retain its starting direction

- Status: Accepted by owner, 2026-12-12
- Scope: owner-authorized early closure of G003/R11 as bounded research, not acceptance of a production UI or every original research criterion.
- Context and evidence: archived G003 closure record at commit `b3fe01b912ba1272fbf778532040e7c960c6f45e`, [R11 candidate evidence](../research/G003-R11-CANDIDATE-EVIDENCE.md), archived branch `research/g003-awaiting-product-ux` at `4a83849e32372cbfe0d42380ad0f31942c802006`. A recoverable copy of retired UI materials is held outside the checkout at `/home/igor/projects/ks-rag-platform-reset-archive-20261214/`.

## Current applicability

The owner-directed [ADR-0007](ADR-0007-LIVE-APPLICATION-DELIVERY.md) retires G003 as an active UI/design input and supersedes the former UI delivery directions below. This ADR remains historical evidence for bounded research and technical component/licensing considerations only. It does not establish a visual baseline, authorize reuse of any former visual artifact or mock code, or claim final G003/product acceptance. Technical and product requirements remain in their owning contracts.

## Decision

1. Retain Mantine as the primary frontend component system. Retain the restrained visual direction, light and dark themes, and compact, readable enterprise-oriented presentation as starting direction. This does not approve each mock layout, control, screen, interaction or production design-system implementation.
2. Retain AG Grid Community where appropriate and TanStack Table and Virtual where better suited. This is not a requirement to use or ship both, a choice of one universal grid, or approval of commercial/paid features. Select per use case, verify current versions, commercial-use licenses, accessibility and free-feature boundaries at adoption. RJSF, graph, PDF/code and other specialized candidates remain provisional.
3. Retain a plugin-first UX principle: plugins can own distinct specialized workflows and interaction layouts. The product is a secure library of heterogeneous, structured and interconnected knowledge, not primarily a plugin launcher, generic chat or document manager. The core owns coherent library organization, discovery, supported standard representations and knowledge access; ingestion/enrichment plugins create and improve assets. Previously published standard knowledge remains accessible when its producing plugin is disabled, unavailable, uninstalled, replaced or upgraded, subject to retention, supported canonical representations, standard readers and current authorization. Plugin-specific functions and unsupported proprietary formats depend on appropriate implementations. Preserve versioning, migration, provenance and retention contracts.
4. Close G003 now with accepted findings and explicit limitations. The owner accepted the corrected B1 research checkpoint for its bounded findings and the conceptual library direction. Earlier rendered product UX was rejected. Incomplete B1 verification remains incomplete and the corrected mock is research evidence only. Stop further mock corrections and B2–B5 showcase work. Preserve the branch and its historical evidence.
5. Defer real specialized viewer, graph, dataset, report, evidence, plugin and agent experiments to their owning implementation goals or roadmap assignment, as mapped in the closure record. Requirements remain in force. No mock success establishes parser correctness, real authorization, durable jobs, publication, source locator fidelity or scale.
6. Superseded by ADR-0007: the proposed G004 reusable UI foundation and its design direction are retired. The verified G002 runtime remains the technical scaffold; real UI work belongs to actual feature goals and is reviewed in the managed application.

> Later decisions: [ADR-0004](ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md) defines retained functional/security gates. [ADR-0007](ADR-0007-LIVE-APPLICATION-DELIVERY.md) supersedes only the former UI direction and delivery path recorded here.

## Rationale and alternatives

The legacy B2–B5 mock sequence duplicated accepted B1 concepts and increasingly simulated contracts that will evolve with real services. Continuing it would spend effort on low-confidence screens without proving production behavior. Early closure retains useful comparative evidence and the owner's product direction while moving consequential validation to real verticals. A report/evidence-only B2 spike was considered, but its source-to-value interaction depends on future real implementation; the owner chose to defer it as well.

## Consequences

- G003's original broad viewport, state, workflow and independent accessibility matrix is not retroactively passed. Recorded actual checks and gaps remain evidence, not a production or accessibility-conformance claim.
- The accepted research did not settle exact versions, specialized library choices or every UI pattern. G003 findings are historical and cannot direct current design; ADR-0007 and the active UX contracts govern.
- Documentation and selected research evidence integrated without the former mock runtime, fixtures, demo tests or dependencies. Retired visual artifacts and plans are archived outside the checkout; Git history remains intact.
- G003's bounded research closure is not final product UI acceptance. G004 is retired as a UI dependency by ADR-0007.
