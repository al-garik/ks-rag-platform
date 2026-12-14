# Engineering instructions

## Start with the product and current task

Use English for project work; explain decisions to the owner clearly, without unnecessary jargon. Read [product context](docs/PRODUCT-CONTEXT.md), [foundation](FOUNDATION.md), [CURRENT](docs/execution/CURRENT.md), and the applicable contracts/decisions. Use the [ordered roadmap](docs/12-ROADMAP.md) for sequence. Do not load historical design attempts or all documents for routine work.

This is a universal self-hosted knowledge platform, not a document manager, generic chatbot or clinical application. Organization/ingestion, enrichment and utilization interoperate through typed contracts. Core owns shared services, policy and standard access; extensions own specialized processing and UI. Check shared designs against unrelated documents, datasets and reports without implementing unused types.

## Deliver actual software

The primary lead owns understanding, design, implementation, verification and integration of the current increment. Read actual code and consumers. Preserve authorization, storage ownership, immutable/sealed publication, search isolation, exact evidence, shared admission and durable recovery; never invent policy or bypass a gate. Escalate material contradictions or changes to accepted decisions.

Use [interaction design](docs/09-UX.md), [UI standard](docs/13-UI-STANDARD.md), [frontend architecture](docs/ui/FRONTEND-ARCHITECTURE.md) and relevant boards for real features. One live managed application. No mock routes, standalone prototype, fake auth, fictitious business data or UI-only foundation. Inspect actual rendered workflows at the fixed preview; owner approves consequential UI before replication. Never reuse G003/G004/G026/G027 design material. Isolated technical fixtures and failure doubles are allowed.

## Work and review

Follow [delivery workflow](docs/14-DELIVERY-WORKFLOW.md) and [model routing](docs/15-MODEL-ROUTING.md). Use one bounded task per fresh primary session; delegate only independent, well-scoped questions or tests. The lead remains responsible; no recursive delegation or committee approvals. Use fresh independent engineering review before integration, rendered UX review for user-facing work and mandatory principal review at designated critical gates. A blocked review is not PASS. Use relevant skills without duplicating planning or acceptance.

Verify Git baseline/status, preserve unrelated changes, record actual commands/results, evidence, limitations and integrated SHA. Follow CURRENT; no unscheduled goals. Commit reviewed work, integrate locally and push only with authorization. CLI goal completion is not acceptance.

## Environment and data safeguards

Follow [development](docs/17-DEV-ENVIRONMENT.md), [endpoint](docs/16-TEST-ENDPOINTS.md) and [private corpus](docs/18-PRIVATE-TEST-CORPUS.md) policies. Preserve global Codex/provider credentials and configuration. Use fixed ports, verified process ownership, isolated real test services and one running owner preview. No unrelated process or volume deletion.

Never expose secrets or private corpus in Git, logs, images, browser bundles or external search/tools. Originals are read-only and uploaded code never executes. Bounded necessary engineering inspection, including configured cloud models, follows doc 18; minimize and redact. Confidential product runtime remains approved-local-only. Agent runtime selection requires applicable [R15](docs/19-AGENT-RUNTIME.md) evidence; engineering agents are not product agents. No unrun test is reported passed.
