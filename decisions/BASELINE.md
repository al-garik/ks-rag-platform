# Accepted operating and technology baseline

The owner selected a self-hosted, commercially usable deployment on the dedicated development machine. [Current decisions](../docs/DECISIONS.md) and [foundation](../FOUNDATION.md) own product and authority requirements; this document records stable engineering environment choices. The [roadmap](../docs/12-ROADMAP.md) owns all work order.

## Stack and service pins

- CPython 3.12.16; FastAPI 0.167.0, Uvicorn 0.56.0, Pydantic 2.14.4, asyncpg 0.32.0, SQLAlchemy Core async 2.1.10 and Alembic 1.20.1 per accepted [ADR-0050](ADR-0050-postgresql-access-and-migrations.md). Use explicit SQL/Core transactions and reviewed Alembic migrations; ORM is optional and not selected for S01.2. React 19.3.1, Vite 8.4.2, TypeScript 5.9.3; Node 24.23.0 at verified environment. Keep existing reproducible lockfiles. Mantine is the shared component primitive direction.
- PostgreSQL 18.7 Alpine 3.24, ArcadeDB 26.12.1 JVM, ClickHouse 26.11.16.15, optional Valkey 9.2.2 Alpine. Exact image tags/digests and resource limits are in actual Compose files. Do not silently substitute. Verify actual platform digest and version when researching. ArcadeDB upgrades may be one-way; use separate volumes across pins.
- PostgreSQL License; ArcadeDB/ClickHouse Apache-2.0; Valkey BSD-3-Clause as recorded in initial evidence. Verify dependency/model licenses and free-edition limits at adoption; LGPL is permitted if obligations are met. Existing service deployment is not proof of graph/search/analytical correctness.
- PostgreSQL-first dispatch baseline, optional Valkey only for verified benefit. Direct LangGraph leads staged R15; selective LangChain/Deep Agents components only on demonstrated need. No runtime contract acceptance inferred from library choice. LiteLLM is explicitly excluded from the direct/transitive product dependency and deployment stack, including SDK and proof/test installation; support owner-configured external LiteLLM endpoints through supported API adapters. The separate engineering provider configuration is unchanged.

## Live development and safety

Approved trusted home-LAN HTTP frontend 5173/5174; backend 8080/8081 internal, stateful services internal, strict port binding and same-origin API/HMR. Real authenticated and confidential development workflows permitted; no added TLS, proxy, tunnel, VPN, private DNS or extra allowlist prerequisite. Explicit development-only transport settings; production HTTPS/hardening required. Follow [environment](../docs/17-DEV-ENVIRONMENT.md). Preserve one managed preview; verify listener/process ownership and stop only confirmed stale owned processes. Targeted project-owned dev/test volume cleanup is allowed only for a demonstrated engineering need after verifying exact ownership and attachments; routine shutdown preserves volumes; no unrelated deletion/prune.

Local seed JSON is disabled non-secret input only; explicit trusted loading/import; no automatic enable/overwrite or second runtime registry. Follow [endpoint](../docs/16-TEST-ENDPOINTS.md) and [private corpus](../docs/18-PRIVATE-TEST-CORPUS.md). Root build-context sentinels, ignored originals and derivatives, no secrets/client exposure.

## Delivery acceptance

The first usable milestones are real identity/account, administration, admitted provider verification, then a DOCX/PDF library and full Knowledge Access Engine, then an evidence-bearing agent. Work directly in one SPA; follow [Workbench patterns](../docs/ui/WORKBENCH-PATTERNS.md), [UI standard](../docs/13-UI-STANDARD.md) and [UI acceptance](../docs/execution/UI-ACCEPTANCE.md). Boards illustrate real feature composition; owner approval is of actual running UI. Independent engineering, rendered UX and designated principal checks are separate. No separate prototype or simulated business path.

Security/integrity remains mandatory: current authority over snapshots, immutable sealed publication, per-mode search isolation, bounded retention/tombstones, restore quarantine and reconciliation, fail-closed provider authorization, cooperative shared capacity across aliases/revisions with finite automatic release. No change to those requirements without explicit owner approval. Numeric operational/quality defaults need measured evidence. [Technical gates](../docs/11-RESEARCH-ACCEPTANCE.md) retain full applicable verification.
