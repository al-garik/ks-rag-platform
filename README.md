# Knowledge & Research Platform

A self-hosted, domain-independent environment for organizing, enriching and using heterogeneous knowledge through standard access, specialized applications and agents.

## Current development state

G000 architecture and G001/G002 technical environment are accepted within their recorded evidence. The live application currently has only the technical health scaffold; product features and visual acceptance are pending. Do not revive retired G003/G004/G026/G027. See [execution ledger](docs/execution/INDEX.md) and [current task](docs/execution/CURRENT.md).

## Start here

| Document | Responsibility |
|---|---|
| [AGENTS.md](AGENTS.md) | Short engineering entry point |
| [Product context](docs/PRODUCT-CONTEXT.md) and [foundation](FOUNDATION.md) | Product, vocabulary, mandatory invariants |
| [Roadmap](docs/12-ROADMAP.md) and [CURRENT](docs/execution/CURRENT.md) | Single ordered plan and next task |
| [Decision ledger](docs/DECISIONS.md) | Accepted, provisional and unresolved decisions |
| [Delivery workflow](docs/14-DELIVERY-WORKFLOW.md) and [model routing](docs/15-MODEL-ROUTING.md) | Work, reviews and local setup checks |
| [UX](docs/09-UX.md), [visual specification](docs/ui/README.md), [frontend architecture](docs/ui/FRONTEND-ARCHITECTURE.md), [UI standard](docs/13-UI-STANDARD.md) | Real application implementation and acceptance |

## Detailed contracts — read as needed

[Product behavior](docs/01-PRODUCT.md), [knowledge model](docs/02-KNOWLEDGE-MODEL.md), [storage/publication](docs/03-STORAGE.md), [report layout](docs/04-REPORT-TABLES.md), [plugins](docs/05-PLUGINS.md), [Knowledge Access](docs/06-KNOWLEDGE-ACCESS.md), [jobs/gateway](docs/07-EXECUTION.md), [security](docs/08-SECURITY-AGENTS.md), [ArcadeDB](docs/10-ARCADEDB.md), [research and acceptance](docs/11-RESEARCH-ACCEPTANCE.md), [agent runtime](docs/19-AGENT-RUNTIME.md).

## Local environment

Use the managed G002 lifecycle (`make dev-up`, `make dev-status`, `make dev-down`) and fixed development ports 5173/8080; isolated tests use 5174/8081. Preserve one live owner preview. See [development environment](docs/17-DEV-ENVIRONMENT.md) for process ownership, hot reload and safe test isolation. See [endpoint configuration](docs/16-TEST-ENDPOINTS.md) for local secret loading and explicit future registry import. Product provider configuration is separate from Codex.

Keep authorized private materials in ignored `test-corpus/`, outputs in `test-corpus-results/`, and originals read-only. Follow [corpus policy](docs/18-PRIVATE-TEST-CORPUS.md); do not commit private content or execute uploaded programs. Portable tests use safe synthetic fixtures. Technical evidence and research history do not establish current feature acceptance.
