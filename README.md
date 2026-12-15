# Knowledge & Research Platform

A self-hosted, domain-independent environment for organizing, enriching and using heterogeneous knowledge through standard access, specialized applications and agents.

## Start here

The accepted S02 Workbench covers initial setup, sign-in, account/preferences, registration, recovery and password change. S03.1 extends profiles and user administration and corrects the shared Workbench interaction/visual foundation; see [CURRENT](docs/execution/CURRENT.md) for actual status and [the owner preview runbook](docs/execution/S02.2-WORKBENCH.md#owner-preview-and-first-administrator).

| Document | Responsibility |
|---|---|
| [AGENTS.md](AGENTS.md) | Engineering entry point |
| [Product context](docs/PRODUCT-CONTEXT.md), [foundation](FOUNDATION.md) | Product, vocabulary, invariants |
| [Roadmap](docs/12-ROADMAP.md), [CURRENT](docs/execution/CURRENT.md), [ledger](docs/execution/INDEX.md) | Ordered work, only current task, actual evidence |
| [Decisions](docs/DECISIONS.md), [stack and operating baseline](decisions/BASELINE.md) | Current accepted and unresolved decisions |
| [Workflow](docs/14-DELIVERY-WORKFLOW.md), [model routing](docs/15-MODEL-ROUTING.md) | Work and review process |
| [UX](docs/09-UX.md), [visual boards](docs/ui/README.md), [frontend architecture](docs/ui/FRONTEND-ARCHITECTURE.md), [UI standard](docs/13-UI-STANDARD.md), [Workbench patterns](docs/ui/WORKBENCH-PATTERNS.md), [UI acceptance](docs/execution/UI-ACCEPTANCE.md) | Actual live application |

## Technical contracts — read as needed

[Product behavior](docs/01-PRODUCT.md), [knowledge model](docs/02-KNOWLEDGE-MODEL.md), [storage/publication](docs/03-STORAGE.md), [structured representations](docs/04-STRUCTURED-REPRESENTATIONS.md), [plugins](docs/05-PLUGINS.md), [knowledge access](docs/06-KNOWLEDGE-ACCESS.md), [jobs/gateway](docs/07-EXECUTION.md), [security](docs/08-SECURITY-AGENTS.md), [graph and retrieval research](docs/10-ARCADEDB.md), [agent runtime](docs/19-AGENT-RUNTIME.md), [research and acceptance](docs/11-RESEARCH-ACCEPTANCE.md), [platform acceptance](docs/execution/PLATFORM-ACCEPTANCE.md), [knowledge acceptance](docs/execution/KNOWLEDGE-ACCEPTANCE.md).

## Local environment

Use `make dev-up`, `make dev-status`, `make dev-down`; fixed development ports 5173/8080, isolated test ports 5174/8081. Preserve one live owner preview. [Development environment](docs/17-DEV-ENVIRONMENT.md) defines process ownership, HMR and test isolation. [Endpoint configuration](docs/16-TEST-ENDPOINTS.md) defines local seed/secret loading; product providers are separate from Codex. The owner-provided local `test-corpus/` is required for applicable real-corpus acceptance alongside appropriate synthetic fixtures; it is not tracked or expected in a fresh clone. Private originals and outputs remain in ignored `test-corpus/` and `test-corpus-results/` under [corpus policy](docs/18-PRIVATE-TEST-CORPUS.md).
