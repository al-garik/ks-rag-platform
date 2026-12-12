# G003 closure: bounded UI and component research

Status: **owner-authorized early closure, 2026-12-12**. The owner accepted the corrected B1 research checkpoint and subsequently authorized closing G003 with its findings, limitations and deferred experiments. This is not retroactive acceptance of the earlier rejected showcase, every original G003 acceptance criterion, or the current mock as a production UI baseline. No more B1 corrections or B2–B5 showcase implementation are active. [ADR-0003](../../../../decisions/ADR-0003-G003-UI-RESEARCH-CLOSURE.md) records accepted decisions.

## Evidence and what it establishes

| Work | Observed evidence | Limit |
|---|---|---|
| R11 candidate research | The archived spike compared Mantine/MUI, TanStack Table/Virtual and AG Grid Community in one app; RJSF rendered nested/conditional forms. The [candidate report](../../../../research/G003-R11-CANDIDATE-EVIDENCE.md) records historical versions, licenses, free-edition boundaries and browser evidence. | Those checks are historical and provisional except the starting directions in ADR-0003. Validate current versions, commercial-use licenses, accessibility and free features at adoption. A synthetic 25-row virtualized page is not a scale benchmark. |
| Rejected first showcase | Owner rejected its product structure and UX: the available component demonstrations did not adequately express the intended knowledge model or workflows. Color direction and candidate components were generally acceptable. See [owner rejection](HANDOFF-OWNER-REJECTED-UX.md). | Preserve its findings and archived code; do not treat its screens or layouts as approved. |
| Corrected B1 | Owner accepted the bounded heterogeneous-library research checkpoint. The dev-only fixture showed collection/KU/artifact navigation, prepared documents and structured/data examples, bounded diagram/list and evidence navigation, plugin entry and availability, plus sampled responsive, RU/EN and theme behavior. [Execution](corrected-b1-execution.md), [engineering](corrected-b1-engineering-review.md) and [rendered UX](corrected-b1-rendered-ux-review.md) reports preserve actual findings, failed reviews, fixes and targeted rechecks. | B1 is not an approved production UI. Synthetic examples are not parsers, real files, backend pagination, a production graph engine, durable jobs, authorization or plugin lifecycle. The last job-origin scroll adjustment was not independently browser re-reviewed; owner deferred further mock-only edge checks. |
| Zoom and isolation | The archived research measured real 200% tab zoom in isolated Chromium for sampled reader, navigation and graph paths; an independent reviewer reproduced factor 2 and measured viewport bounds. Historical final-tree build/config/demo and HTTP smoke outcomes are recorded in [execution evidence](corrected-b1-execution.md); the production build excluded the checked mock sentinels. | Zoom was sampled in headless Chromium and EN/light; branded Chrome, full theme/locale combinations and a visual capture of the zoomed mobile graph legend were not established. Historical tests apply to the archived mock, not the current main checkout. |

## Accepted starting direction

Mantine is the primary frontend component system. Retain the restrained, compact, readable enterprise-oriented visual direction and both light and dark themes. Use AG Grid Community where appropriate and TanStack Table/Virtual where better suited; neither is universal or required everywhere. Plugin-first means specialized plugins can own distinct workflows; core owns the heterogeneous knowledge library and supported standard knowledge access. Standard retained, authorized ingested knowledge must remain readable without its producer's UI, where data and readers exist. No particular mock component, workflow layout or interaction becomes a production baseline merely by this decision.

RJSF and other specialized packages are provisional; no exact version, graph engine, report renderer, PDF/code viewer or form framework is frozen. The choice of Mantine is a starting direction, not a claim that the B1 provider alone validated all real Mantine controls. [UX lessons](../../../09-UX.md#product-direction-and-g003-lessons) explain why component-led product design, repeated generic layouts, launcher/DMS framing, universal agent chat/settings, producer-UI dependency, obligatory backend concepts and conflating tests with owner UX acceptance were rejected.

## Original criteria not completed

Owner-authorized closure supersedes the requirement to finish the original comprehensive mock matrix; it does not mark unperformed work PASS. The complete viewport × theme × locale × workflow/state matrix, full keyboard journeys, screen-reader/status-announcement assessment, measured contrast, physical touch, all mock loading/error/stale/offline/reconnect behaviors and final owner acceptance of the rejected seven-screen showcase were not completed. Exact job-origin scroll restoration after the final adjustment was not independently re-reviewed. Real private-corpus format-specific viewer tests were NOT RUN; only a bounded local inventory was recorded. No accessibility conformance, real parser, authorization, source locator, performance or recovery claim follows from the experiments. The earlier failed reviews remain historical evidence and their scoped subsequent dispositions must be read with them.

## Deferred requirements and destinations

Phase 2–5 verticals have no individual goal IDs yet; **roadmap refinement must assign them**. Phase names are destinations, not completed goals or permission to start them.

| Requirement / experiment | Destination and existing gates |
|---|---|
| Actual document, PDF/DOCX, code and structured-content viewers; format parsing and stable source locators | Phase 2 first document/reader vertical and R05/A07; code extraction also Phase 4. Individual implementation goals require assignment. G004 may supply generic shell primitives only. |
| Complex report rendering: headers, spans, continuation, notes, source layout vs semantics and observations | Phase 3 report vertical, R04/A08; individual goal requires assignment. No G003 B2 report mock is required. |
| Bounded graph visualization, expansion, accessible list and realistic volume | Phase 4 graph/enrichment vertical; G005/R01 and G006/R02 are backend prerequisites only. Graph UI goal and any library decision require assignment. |
| Dataset interaction, typed grids, server-side paging/filtering, scale and XPT semantics | Phase 3 Data API/dataset vertical; full R03/R10 and A09. G010 is only the narrow namespace prerequisite. Assign a specific implementation goal later. |
| Source/chunk/value/evidence navigation, exact identities and source-faithful selection | Phase 2 document/search/evidence and R05/A07; value/cell evidence in Phase 3 report/data verticals, A08/A09. Assign vertical goals during refinement. |
| Plugin-specific configuration, forms, UI contributions and lifecycle | Phase 2 plugin SDK/authoring and R07; Phase 5 agent registry/runtime where applicable. Form/SDK goals and exact library selection require assignment; B1 static registry is not an SDK. |
| Real ingestion, upload, parsing, publication and review | Phase 2 document ingestion vertical, R05/R07 and A03/A04/A05/A07/A11. G019/G020, G012 and G017 are prerequisites, not the ingestion owner. Assign an ingestion goal. |
| Intra-document and cross-artifact enrichment | Phase 4 enrichment vertical, R06/R13 and A10; assign a goal. G016 supplies gateway capability but does not own enrichment. |
| Plugin-specific agent experiences, sessions, streaming and evidence | Phase 5 agent vertical; R15/ADR before freezing runtime contracts and A15 before pilot. G016/G017 provide gateway/jobs; assign R15 and agent UI/runtime goal IDs in refinement. |
| Real auth, safe access, persistent jobs and administration | Existing G009/G011/G013 and G007/G017/G018/G015 own their scoped parts; full integration remains subject to their own criteria. |

All product, security, real-corpus, accessibility and functional requirements remain in their owning documents. The owner stopped further mock implementation, not real validation of future features.

## Archived work and next session

Research branch: `research/g003-awaiting-product-ux`, preserved at `4a83849e32372cbfe0d42380ad0f31942c802006`; corrected B1 checkpoint `226717e76603322c345eccbda30cc7a9525042aa`; prior rejected WIP `4955e96a86fff9c65660e74e672bcf6fbf111e58`. Full historical records and source remain available through that branch; paths and preview URLs in historical reports describe that archived checkout, not main. The integrated main checkout contains documentation and selected evidence, not the G003 mock runtime.

Potential reuse is reference material only: archived `frontend/src/g003/ArtifactGrid.tsx` for table candidate experiments; `LibraryViews.tsx` and `GraphViews.tsx` for interaction ideas; `demo/navigation.ts`, `demo/graph.ts` and static registry for fixture and navigation experiments. They contain mock-specific assumptions and must not be copied wholesale or treated as production auth, SDK or validated UI; review against real requirements before selective reuse.

Next: start a fresh G004 session from the integrated main commit, read the founding invariants, this closure and ADR, `docs/09-UX.md`, `docs/13-UI-STANDARD.md` and `docs/execution/goals/G004.md`. Review G004's actual detailed scope and decomposition separately; do not implement or plan it as part of G003 closure. Establish the managed preview's current listener/checkout ownership before any later change. No push is authorized.
