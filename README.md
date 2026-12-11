# Knowledge & Research Platform — founding design

**Baseline 0.6 · 2026-12-11 · English · for Codex/Superpowers**

Start with [FOUNDATION.md](FOUNDATION.md), then read all documents below for initial planning; later goals use targeted contract reads. This is a product and architecture baseline, not a claim that the system is implemented. The original conversation and RAG-PLAN are background, not competing specifications. This baseline incorporates the later user decisions and explicitly marks remaining engineering hypotheses.

| Document | Responsibility |
|---|---|
| [FOUNDATION](FOUNDATION.md) | Mission, mandatory invariants, decision authority |
| [Product behavior](docs/01-PRODUCT.md) | User flows, collection/KU behavior, permissions |
| [Knowledge model](docs/02-KNOWLEDGE-MODEL.md) | Entities, identity, revisions, relations, evidence |
| [Storage and publication](docs/03-STORAGE.md) | Physical ownership, atomic visibility, restore |
| [Report tables](docs/04-REPORT-TABLES.md) | Layout, semantic axes, observations, review |
| [Plugins and enrichment](docs/05-PLUGINS.md) | SDK, workflow, interoperability, intra-document and cross-artifact links |
| [Knowledge access](docs/06-KNOWLEDGE-ACCESS.md) | Search, traversal, computation, multilingual retrieval |
| [Jobs and model scheduling](docs/07-EXECUTION.md) | Durable state, Valkey, realtime, quotas, global admission |
| [Security and agents](docs/08-SECURITY-AGENTS.md) | Enforcement, tools, working files, governance |
| [UX blueprint](docs/09-UX.md) | Real application foundation, screens, standard components |
| [Production UI standard](docs/13-UI-STANDARD.md) | Mandatory visual, interaction and browser-review gates |
| [Delivery workflow](docs/14-DELIVERY-WORKFLOW.md) | Fresh goals, reviews, commits and integration |
| [Engineering model routing](docs/15-MODEL-ROUTING.md) | Existing global agents, cost-aware delegation and escalation |
| [Test endpoint bootstrap](docs/16-TEST-ENDPOINTS.md) | Local secret-safe seed and persistent registry import |
| [Development environment](docs/17-DEV-ENVIRONMENT.md) | Fixed ports, hot reload, managed runtime, live preview |
| [Private test corpus](docs/18-PRIVATE-TEST-CORPUS.md) | Real-study fixtures, limited engineering access, safe testing |
| [Agent runtime](docs/19-AGENT-RUNTIME.md) | Orchestration candidates, plugin configuration, durable execution and R15 |
| [ArcadeDB engineering brief](docs/10-ARCADEDB.md) | Native features and required verification |
| [Research and acceptance](docs/11-RESEARCH-ACCEPTANCE.md) | Experiments, gates, negative cases |
| [Roadmap](docs/12-ROADMAP.md) | Incremental implementation and delivery |
| [Decision ledger](docs/DECISIONS.md) | Accepted, provisional, open, rejected |
| [Fixture study](research/FIXTURE-STUDY.md) | Actual supplied ksTFL inspection and simulated cases |
| [References](research/REFERENCES.md) | Sources and verification limitations |

Use [AGENTS.md](AGENTS.md) as the engineering entry point. Copy only the documents into a new repository (no previous implementation is assumed). The fixture study records observations, not clinical validity. Source documents are not duplicated into this package; obtain authorized local copies before running fixture tests.

## Local setup before Codex
Copy `config/model-endpoints.example.json` to `config/model-endpoints.local.json` and `.env.example` to `.env.local`; fill authorized test endpoints and secrets locally, chmod 600, do not commit. Project `.codex/config.toml` uses existing global provider/agents with proposed Luna default, three concurrent threads and Playwright MCP enabled. Verify effective config and model availability; no global config replacement. Start initial critical review explicitly with `codex -m gpt-6.2-sol -c model_reasoning_effort=high`, then plan ordinary goals with Luna. See docs/15–17. The seed importer and dev lifecycle scripts are implementation deliverables, not existing commands.

## Real-study test corpus
Create `test-corpus/` at the repository root and place authorized research artifacts there before corpus-dependent goals. The directory is deliberately absent from the archive and ignored by Git. Keep private outputs in `test-corpus-results/` (also ignored), or a controlled ignored runtime volume. Agents must discover actual contents locally and follow [the private corpus policy](docs/18-PRIVATE-TEST-CORPUS.md). Codex and configured engineering subagents may inspect selected real content when necessary, including via cloud engineering models. Prefer local deterministic analysis, minimize disclosure and keep full private evidence local. Confidential runtime processing remains local-endpoint-only. Portable synthetic tests and private corpus tests are separate suites.
