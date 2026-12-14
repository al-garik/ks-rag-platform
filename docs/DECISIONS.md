# Decision ledger

Accepted = owner explicitly agreed or requirement carried from original plan and not superseded. Provisional = recommended by design author, needs engineering validation/owner review if materially changes behavior. Open = must select. Rejected = not in v1. Record new ADRs in `decisions/ADR-XXXX.md` with context, alternatives, experiment, consequences, migration and status.

| ID | Status | Decision |
|---|---|---|
| D01 | Accepted | PostgreSQL control plane; ArcadeDB per collection; ClickHouse analytical plane |
| D02 | Accepted | User-selected collection scopes, independent agent queries, no persistent cross-collection relation layer; typed cross-store links within a collection |
| D03 | Accepted | Typed KU with optional folders and compatible contracts; collection-level import needs no manual KU setup. User-selected simple/composite ingestion may organize compatible groupings through authorized core services. No mandatory collection structure. |
| D04 | Accepted | Immutable source and published representations; simple replacement + optional metadata, no full DMS |
| D05 | Accepted | Knowledge Access Engine with full initial retrieval per D47; original unchanged |
| D06 | Accepted | Ingestion/enrichment independently runnable; optional intra-/cross-object enrichment, including composition within ingestion; hypotheses visible |
| D07 | Accepted | Plugin packages including agent plugins and UI contributions; data remains readable without plugin |
| D08 | Accepted | Roles admin/owner/contributor/viewer; admin-only grants, internal request catalog, no reviewer role |
| D09 | Accepted | Read-only authoritative knowledge for agents, quotas/cleanup for working artifacts; no uploaded code execution |
| D10 | Accepted | Data API first, future agent-authored code sandbox; no R runtime requirement |
| D11 | Accepted | Durable jobs, progress/ETA honesty, pause/resume/cancel, reload survival, global endpoint concurrency controls |
| D12 | Accepted | Real UI/admin foundation, standard readers and HITL through actual owning verticals. Owner visual acceptance on the managed app; no standalone mock or UI-only foundation. |
| D13 | Accepted | Russian-first, self-hosted OSS commercial use, local-only confidential policy, configurable endpoints |
| D14 | Provisional | Valkey Streams for dispatch/wakeup; PostgreSQL authoritative job ledger and reservation state; SSE transport |
| D15 | Provisional | Per-asset-generation ClickHouse tables, compatible shared typed projections; choose sorting/indexing experimentally |
| D16 | Provisional | Versioned canonical structured representations in suitable storage; graph identity/relations, typed analytical projections where applicable; no extra document DB by default |
| D17 | Accepted logical separation; physical mechanism provisional | SourceRevision / Representation / SearchGeneration separation and PostgreSQL publication manifest protocol; verify sealing and search topology before production schema |
| D18 | Provisional | Regular graph edges with properties; namespaced type registry and orthogonal capabilities |
| D19 | Provisional | Modular backend, workers, Compose, React/TS/Vite, declarative forms + reviewed compiled contributions |
| D20 | Provisional | First-release profile-count limit subject to S07 evidence; versioned compatible index profiles and independent retrieval strategies, no permanent one-space schema constraint |
| D21 | Accepted policy; field-level implementation open | Strictest sensitivity for session/history/output, external web tools blocked in confidential sessions; safe catalog projection and approved fields |
| D22 | Open | Production identity implementation (owner-approved direction in D51/D52), exact queue library, exact UI versions and specialized viewer choices, and object-storage backend; accepted stack and service pins are in decisions/BASELINE.md |
| D23 | Open | Atomic visibility/index isolation and read snapshot protocol, proven with actual ArcadeDB version |
| D24 | Open | Model/encoder/rerank/parser selection, RU analyzers, retrieval strategy defaults, performance targets |
| D25 | Open | Retention defaults, resource quotas, backup schedule and measured RPO/RTO. Endpoint-specific exceptions may be proposed under D36. |
| D26 | Rejected v1 | DuckDB comparison, separate vector DB by default, graph federation, executing uploaded code, arbitrary SQL, global entity auto-merge |
| D27 | Deferred | Third-party plugin sandbox, generated Python runtime, full release snapshots, distributed HA, advanced evaluation studio |
| D28 | Accepted | Dedicated development machine, managed owned processes, hot reload and owner preview. Development frontend/backend 5173/8080, isolated test frontend/backend 5174/8081. direct HTTP approved over the trusted LAN; product authentication remains an application requirement implemented from S02. |
| D29 | Accepted | Local test endpoint bootstrap transitioning to persistent UI-managed registry; separate from Codex provider |
| D30 | Accepted | One accountable primary lead may use Codex or Freehand under the shared workflow; Codex five-delegate/model routing remains unchanged. Freehand has no sandbox/approval gate and does not inherit D32 corpus access. Verify the selected local setup before implementation; see [workflow](14-DELIVERY-WORKFLOW.md) and [model routing](15-MODEL-ROUTING.md). |
| D31 | Accepted | Owner-provided private heterogeneous corpus under test-corpus/ for applicable testing; never commit corpus or sensitive derivatives |
| D32 | Accepted | Limited necessary real-corpus inspection by configured Codex engineering models/subagents is permitted, including cloud models; this permission does not extend to Freehand without explicit task-specific owner authorization; minimize disclosure, prohibit bulk transfer and external search disclosure; Confidential product runtime policy unchanged (doc 18) |
| D33 | Provisional | Reuse self-hostable agent orchestration; LangGraph leading candidate, selective LangChain/Deep Agents SDK; platform retains authority, validate R15 before freezing runtime (doc 19) |
| D34 | Accepted | PostgreSQL owns publication-head selection. Published generations are sealed after verified write completion, with explicit compatibility and dependency membership. Search isolation gates each affected retrieval capability. Material reductions require owner approval. Physical topology remains open under D23. |
| D35 | Accepted | Current authorization and classification take precedence over execution snapshots. Lineage, bounded retention, non-content-bearing tombstones and honest reproducibility status are required. Quarantine restores until security, deletion, credentials and runnable work are reconciled. Numeric defaults remain open under D25. |
| D36 | Accepted | Strict fail-closed admission by default for uncertain provider requests, across aliases and configuration revisions. Release after confirmed termination or verified, audited operator reset. Other policies are explicit, endpoint-specific, configurable and subject to owner approval of residual risk. |
| D37 | Accepted | Platform owns authorization, model gateway, knowledge access, tool registry, job management and working space. Runtime contracts support advanced workflows and recovery. Agent engine selection stays provisional under D33. |
| D38 | Accepted | Accepted development stack and service image pins, owner-approved direct HTTP LAN access to Vite ports 5173/5174 for ordinary authenticated/confidential development workflows, backend/stateful ports internal by default, explicit development-only transport settings, production HTTPS/hardening at release, and explicit local endpoint seed/secret loading. See [operating baseline](../decisions/BASELINE.md). |
| D39 | Accepted direction | React/TypeScript/Vite, Mantine primitives; specialized components selected by real consumer evidence. |
| D40 | Accepted | Early real identity, administration, registry and admitted provider verification; no real inference outside shared Gateway. |
| D41 | Accepted | Universal rich typed knowledge contracts; independent organization/ingestion, enrichment and utilization; media, semantic, corpus, representation and storage axes remain independent. |
| D42 | Accepted | Incremental real capabilities; staged R15-A/R15-B and A15, with all applicable safety and later gates. |
| D43 | Accepted | One real SPA, fixed managed preview; owner visual approval on working feature; no separate prototype. |
| D44 | Accepted | One ordered roadmap and bounded current task; primary session leads implementation; use actual consumer evidence. |
| D45 | Accepted 2026-12-14 | Username/password, optional contact email, admin-issued expiring single-use invitation with assigned role/team and optional login binding, manual delivery; no mandatory SMTP or email verification. |
| D46 | Accepted 2026-12-14 | DOCX and PDF first; precise format-specific source locators, shared typed knowledge contracts. |
| D47 | Accepted 2026-12-14 | Full initial exact/BM25/dense/sparse/hybrid/fusion/reranking and graph-assisted retrieval; early pinned ArcadeDB graph/schema/metadata/heterogeneous cross-store and full search-isolation research. No silent reduction. |
| D48 | Accepted direction | Independently composable user-selected ingestion, enrichment and utilization; no producer or storage dependency for compatible consumers. Prove simple/composite ingestion, independent enrichment and consumer/cross-store interoperability before production knowledge schema; verify actual modular capabilities before first agent acceptance. |
| D49 | Accepted implementation sequence (consolidation authorized 2026-12-14) | After first DOCX/PDF imports, a limited independent typed-input and exact Data API capability, standalone enrichment and small composite ingestion prove real heterogeneous cross-store interoperability before MS2. Choose actual typed-input format at S07 based on evidence; no mandatory collection type, full analytics or broad SDK. |
| D50 | Accepted 2026-12-14 | Select SQLAlchemy Core async 2.1.10 with the approved asyncpg 0.32.0 driver and Alembic 1.20.1 for PostgreSQL data access and reviewed migrations; explicit SQL/Core transactions, ORM optional and not selected for S01.2. See [ADR-0050](../decisions/ADR-0050-postgresql-access-and-migrations.md) and [S01.1 proof](../research/S01.1-POSTGRESQL-TOOLING.md). |
| D51 | Owner-approved 2026-12-14; S01.3 owner-accepted complete; integrated upstream at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`; same-session review substitution is owner-approved, not independent attestation | Canonical immutable and non-recycled ASCII usernames; NFC 15–128-code-point passwords and approved Argon2id profile subject to capacity checks; owner amendment (2026-12-14) supersedes password blocklists and excludes offline/online screening and its dependencies; irreversible local bootstrap, bounded invitations and separate audited recovery. Owner-approved follow-up: authenticated self-service password change in S02.3; self-editable PostgreSQL profile, separate from login or authority, in S03.1. [ADR-0051](../decisions/ADR-0051-identity-credentials-and-account-entry.md). |
| D52 | Owner-approved 2026-12-14; S01.3 owner-accepted complete; integrated upstream at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`; same-session review substitution is owner-approved, not independent attestation | Opaque revocable browser sessions with configurable 60 min idle / 24 h absolute defaults, 10 min freshness, no remember-me, bounded abuse and configurable audit/diagnostic retention. Browser lifetime is separate from durable execution authority; no implicit admin content access. Abuse numbers require S02.1 measurements. Self-grant remains open at S07.11; identity encodes neither outcome. [ADR-0052](../decisions/ADR-0052-browser-session-and-current-authority.md). |

D14 remains provisional. Investigate PostgreSQL-first dispatch as the comparison baseline and prefer Valkey where verified benefits justify it. Direct LangGraph leads R15. Neither investigation changes required behavior.

Physical mechanisms and library choices remain evidence-gated under D34–D37; accepted logical and policy requirements remain mandatory. D23 blocks release of affected retrieval capabilities. D29 seed field names remain proposed defaults. Verify the adopted engineering setup against the installed CLI and provider in S00.

Before persistent schemas, S01.1 evaluates established PostgreSQL access and migration tooling, including SQLAlchemy Core/ORM and Alembic. Before ingestion, S08.1 selects a proportionate backend behind a stable interface, including managed filesystem and service options. Selection precedes implementation.

Prefer commercially usable open-source dependencies. LGPL licensing is permitted when applicable obligations are met; do not reject suitable established dependencies or create replacements solely to avoid LGPL. `asyncpg` remains approved; revisit PostgreSQL driver choice only when subsequent engineering justifies it, including agent-runtime persistence.
