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
| D12 | Accepted, delivery amended by D43 | Real UI/admin foundation, standard readers and HITL through actual owning verticals. Owner visual acceptance on the managed app; no standalone mock or UI-only foundation. |
| D13 | Accepted | Russian-first, self-hosted OSS commercial use, local-only confidential policy, configurable endpoints |
| D14 | Provisional | Valkey Streams for dispatch/wakeup; PostgreSQL authoritative job ledger and reservation state; SSE transport |
| D15 | Provisional | Per-asset-generation ClickHouse tables, shared report projections; choose sorting/indexing experimentally |
| D16 | Provisional | Canonical report layout JSON in object storage, graph index/semantic metadata and typed ClickHouse projection; no extra document DB |
| D17 | Provisional | SourceRevision / Representation / SearchGeneration separation and PostgreSQL publication manifest protocol |
| D18 | Provisional | Regular graph edges with properties; namespaced type registry and orthogonal capabilities |
| D19 | Provisional | Modular backend, workers, Compose, React/TS/Vite, declarative forms + reviewed compiled contributions |
| D20 | Provisional | One active dense and sparse profile per collection; independent retrieval strategy |
| D21 | Provisional | Strictest sensitivity for session/history/output, external web tools blocked in confidential sessions; safe catalog fields |
| D22 | Open | Auth implementation, exact queue library, exact UI versions and specialized viewer choices, and object-storage backend; G001 accepts the backend/frontend stack and service pins in ADR-0002; D39 records the accepted UI starting direction |
| D23 | Open | Atomic visibility/index isolation and read snapshot protocol, proven with actual ArcadeDB version |
| D24 | Open | Model/encoder/rerank/parser selection, RU analyzers, retrieval strategy defaults, performance targets |
| D25 | Open | Retention defaults, resource quotas, backup schedule and measured RPO/RTO. Endpoint-specific exceptions may be proposed under D36. |
| D26 | Rejected v1 | DuckDB comparison, separate vector DB by default, graph federation, executing uploaded code, arbitrary SQL, global entity auto-merge |
| D27 | Deferred | Third-party plugin sandbox, generated Python runtime, full release snapshots, distributed HA, advanced evaluation studio |
| D28 | Accepted | Dedicated development machine, managed owned processes, hot reload and owner preview. Development frontend/backend 5173/8080, isolated test frontend/backend 5174/8081. G001 selects direct HTTP over the trusted LAN; product authentication remains an application requirement implemented from G011. |
| D29 | Accepted | Local test endpoint bootstrap transitioning to persistent UI-managed registry; separate from Codex provider |
| D30 | Prior convention; proposed replacement D44 | Project-scoped delegated team by default, with exact routing and justified global exceptions documented in [model routing](15-MODEL-ROUTING.md). |
| D31 | Accepted | Owner-provided private real-study corpus under test-corpus/ for applicable testing; never commit corpus or sensitive derivatives |
| D32 | Accepted | Limited necessary real-corpus inspection by configured Codex engineering models/subagents is permitted, including cloud models; minimize disclosure, prohibit bulk transfer and external search disclosure; Confidential product runtime policy unchanged (doc 18) |
| D33 | Provisional | Reuse self-hostable agent orchestration; LangGraph leading candidate, selective LangChain/Deep Agents SDK; platform retains authority, validate R15 before freezing runtime (doc 19) |
| D34 | Accepted | PostgreSQL owns publication-head selection. Published generations are sealed after verified write completion, with explicit compatibility and dependency membership. Search isolation gates each affected retrieval capability. Material reductions require owner approval. Physical topology remains open under D23. |
| D35 | Accepted | Current authorization and classification take precedence over execution snapshots. Lineage, bounded retention, non-content-bearing tombstones and honest reproducibility status are required. Quarantine restores until security, deletion, credentials and runnable work are reconciled. Numeric defaults remain open under D25. |
| D36 | Accepted | Strict fail-closed admission by default for uncertain provider requests, across aliases and configuration revisions. Release after confirmed termination or verified, audited operator reset. Other policies are explicit, endpoint-specific, configurable and subject to owner approval of residual risk. |
| D37 | Accepted | Platform owns authorization, model gateway, knowledge access, tool registry, job management and working space. Runtime contracts support advanced workflows and recovery. Agent engine selection stays provisional under D33. |
| D38 | Accepted | G001 development stack and service image pins, owner-approved direct HTTP LAN access to Vite ports 5173/5174 for ordinary authenticated/confidential development workflows, backend/stateful ports internal by default, explicit development-only transport settings, production HTTPS/hardening at release, and explicit local endpoint seed/secret loading. See [ADR-0002](../decisions/ADR-0002-G001-STACK-AND-PREVIEW.md). |
| D39 | Technical component direction retained; prior visual baseline superseded by D43 | Mantine remains an existing component primitive choice; grid/viewer libraries remain capability-specific evidence-gated. No earlier layout, prototype, screenshot or component showcase is a production design baseline. |
| D40 | Accepted owner requirement | Early functional foundation delivers real PostgreSQL, secure identity, invited registration, admin, persistent model configuration and authorized operation verification through shared admission. See [ADR-0004](../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md). |
| D41 | Accepted owner clarification | Complete domain independence, semantically rich shared contracts and three interoperable product activities. The supplied clinical study is integration evidence only. See [ADR-0005](../decisions/ADR-0005-DOMAIN-INDEPENDENCE.md). |
| D42 | Accepted incremental strategy; UI path superseded by D43 | Early real document agent, staged R15-A/R15-B and A15, with applicable technical gates and advanced cases retained. No gate passed. See [ADR-0006](../decisions/ADR-0006-INCREMENTAL-PRODUCT-DELIVERY.md). |
| D43 | Owner-directed live delivery reset; visual implementation approval pending | Retire G003/G004/G026/G027 from active execution and design inputs; preserve G001/G002 and technical/security contracts. New static design is the candidate target; first actual UI in G011 and subsequent real feature slices on the managed preview, owner accepts there. See [ADR-0007](../decisions/ADR-0007-LIVE-APPLICATION-DELIVERY.md). |
| D44 | Proposed, owner approval required | Ordered delivery, one lead and focused delegates, explicit SPA architecture; [ADR-0008](../decisions/ADR-0008-DELIVERY-CONSOLIDATION.md). Preserve technical gates and D43. |

[ADR-0001](../decisions/ADR-0001-G000-OWNER-DECISION.md) records accepted G000 direction. D14 remains provisional. Investigate PostgreSQL-first dispatch as the comparison baseline and prefer Valkey where verified benefits justify it. Direct LangGraph leads R15. Neither investigation changes required behavior.

D14-D21 remain provisional implementation choices subject to D34-D37. D23 blocks release of affected retrieval capabilities. D29 seed field names remain proposed defaults. Verify the adopted engineering setup against the installed CLI and provider in S00.

Within S01, before persistent control-plane schema/migration implementation, the retained G019 gate evaluates established PostgreSQL access and migration tooling, including SQLAlchemy Core/ORM and Alembic. Within S07, before ingestion requires blob storage, the retained G020 gate selects a proportionate backend behind a stable interface, including managed filesystem and service options. Neither gate reopens G001 or implements its component.

Prefer commercially usable open-source dependencies. LGPL licensing is permitted when applicable obligations are met; do not reject suitable established dependencies or create replacements solely to avoid LGPL. `asyncpg` remains approved for G002; revisit PostgreSQL driver choice only when subsequent engineering justifies it, including agent-runtime persistence.
