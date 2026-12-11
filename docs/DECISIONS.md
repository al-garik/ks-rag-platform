# Decision ledger

Accepted = owner explicitly agreed or requirement carried from original plan and not superseded. Provisional = recommended by design author, needs engineering validation/owner review if materially changes behavior. Open = must select. Rejected = not in v1. Record new ADRs in `decisions/ADR-XXXX.md` with context, alternatives, experiment, consequences, migration and status.

| ID | Status | Decision |
|---|---|---|
| D01 | Accepted | PostgreSQL control plane; ArcadeDB per collection; ClickHouse analytical plane |
| D02 | Accepted | User-selected collection scopes, independent agent queries, no cross-DB relation layer |
| D03 | Accepted | Typed KU with optional folders, compatible formats, composite plugins, empty KU if simple |
| D04 | Accepted | Immutable source and published representations; simple replacement + optional metadata, no full DMS |
| D05 | Accepted | Knowledge Access Engine; exact/BM25/dense/sparse as applicable; original unchanged |
| D06 | Accepted | Ingestion/enrichment independently runnable; optional intra-document enrichment; hypotheses visible |
| D07 | Accepted | Plugin packages including agent plugins and UI contributions; data remains readable without plugin |
| D08 | Accepted | Roles admin/owner/contributor/viewer; admin-only grants, internal request catalog, no reviewer role |
| D09 | Accepted | Read-only authoritative knowledge for agents, quotas/cleanup for working artifacts; no uploaded code execution |
| D10 | Accepted | Data API first, future agent-authored code sandbox; no R runtime requirement |
| D11 | Accepted | Durable jobs, progress/ETA honesty, pause/resume/cancel, reload survival, global endpoint concurrency controls |
| D12 | Accepted | Real UI/admin foundation plus future-feature mocks, standard viewers and HITL |
| D13 | Accepted | Russian-first, self-hosted OSS commercial use, local-only confidential policy, configurable endpoints |
| D14 | Provisional | Valkey Streams for dispatch/wakeup; PostgreSQL authoritative job ledger and reservation state; SSE transport |
| D15 | Provisional | Per-asset-generation ClickHouse tables, shared report projections; choose sorting/indexing experimentally |
| D16 | Provisional | Canonical report layout JSON in object storage, graph index/semantic metadata and typed ClickHouse projection; no extra document DB |
| D17 | Provisional | SourceRevision / Representation / SearchGeneration separation and PostgreSQL publication manifest protocol |
| D18 | Provisional | Regular graph edges with properties; namespaced type registry and orthogonal capabilities |
| D19 | Provisional | Modular backend, workers, Compose, React/TS/Vite, declarative forms + reviewed compiled contributions |
| D20 | Provisional | One active dense and sparse profile per collection; independent retrieval strategy |
| D21 | Provisional | Strictest sensitivity for session/history/output, external web tools blocked in confidential sessions; safe catalog fields |
| D22 | Open | Backend language/framework, object store, auth implementation, exact queue library, UI libs and versions |
| D23 | Open | Atomic visibility/index isolation and read snapshot protocol, proven with actual ArcadeDB version |
| D24 | Open | Model/encoder/rerank/parser selection, RU analyzers, retrieval strategy defaults, performance targets |
| D25 | Open | Retention defaults, resource quotas, endpoint uncertainty drain policy, operational backup RPO/RTO |
| D26 | Rejected v1 | DuckDB comparison, separate vector DB by default, graph federation, executing uploaded code, arbitrary SQL, global entity auto-merge |
| D27 | Deferred | Third-party plugin sandbox, generated Python runtime, full release snapshots, distributed HA, advanced evaluation studio |
| D28 | Accepted | Dedicated development machine; authorized project setup; fixed agreed ports, managed owned processes, hot reload and live owner preview |
| D29 | Accepted | Local test endpoint bootstrap transitioning to persistent UI-managed registry; separate from Codex provider |
| D30 | Provisional | Existing eight global agents, Luna default, Max/Flash implementation, Terra UX, Sol critical escalation; three project threads; Playwright MCP enabled |

| D31 | Accepted | Owner-provided private real-study corpus under test-corpus/ for applicable testing; never commit corpus or sensitive derivatives |
| D32 | Accepted | Limited necessary real-corpus inspection by configured Codex engineering models/subagents is permitted, including cloud models; minimize disclosure, prohibit bulk transfer and external search disclosure; Confidential product runtime policy unchanged (doc 18) |

D14–D21 are not represented as owner-ratified decisions. In particular Valkey is a recommendation rather than an imposed Redis choice. D23 is a release blocker, not solved merely by marking a PostgreSQL row active.


D28 concrete port values and D29 seed field names are proposed implementation defaults, not ratified public contracts. D30 must be verified against actual installed CLI/provider.

| D33 | Provisional | Reuse self-hostable agent orchestration; LangGraph leading candidate, selective LangChain/Deep Agents SDK; platform retains authority, validate R15 before freezing runtime (doc 19) |
