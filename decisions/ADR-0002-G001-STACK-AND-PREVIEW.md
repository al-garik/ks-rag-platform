# ADR-0002 — G001 stack and LAN preview

- **Status:** Accepted by owner on 2026-12-11. G001 research is complete; owner-device browser/HMR verification is an implementation acceptance check for G002.
- **Date:** 2026-12-11
- **Scope:** G002 boot/runtime, early integration services, endpoint seed loading, and owner browser preview only
- **Baseline:** `d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30`; researched from integrated `main` at `b960a5f2a52b641dbb52dfb0b685afdfe5d97db2`
- **Evidence:** [G001 R12 report](../research/G001-R12-ENVIRONMENT-EVIDENCE.md)

## Context

G002 needs a minimal maintainable runtime for a Python document-processing and provisional agent ecosystem, plus the already accepted PostgreSQL/ArcadeDB/ClickHouse services. The dedicated host has Python 3.12.3, Node 24.23.0, Docker Engine 29.10.1 / Compose 5.8.1, 12 logical CPUs, 23 GiB RAM and 333 GB free disk. The four approved app ports are unoccupied. Effective Docker root-context exclusion was already verified with synthetic sentinels by G000 C5.

The dedicated development machine is on the owner's private home LAN behind double NAT. The owner approves direct HTTP access to development previews on that LAN, including authenticated application development and testing with private corpus data. Binding Vite to `0.0.0.0` or the appropriate LAN interface is acceptable. No TLS, proxy, VPN, tunnel, private DNS, added firewall rule or IP allowlist is a prerequisite. This is a trusted development environment, not a production deployment; backend and stateful service ports remain internal by default.

## Accepted decisions

1. Use CPython 3.12.16 with FastAPI 0.167.0, Uvicorn 0.56.0 and Pydantic 2.14.4 for the initial backend. Use React 19.3.1, Vite 8.4.2 and TypeScript 5.9.3 for the frontend. Start with asyncpg 0.32.0 for PostgreSQL access. G002 verifies the accepted pins with a smoke/build check.
2. Pin G002 services by exact image tag and captured digest: PostgreSQL 18.7 Alpine 3.24, ArcadeDB 26.12.1 JVM, ClickHouse 26.11.16.15, and optional Valkey 9.2.2 Alpine behind an isolated opt-in profile. The exact image references/digests and constraints are in the evidence report. No database or queue port is published to the host/LAN.
3. Bind development Vite on 5173 and isolated test Vite on 5174 to `0.0.0.0` or the appropriate LAN interface. Set strict ports and same-origin HMR; do not impose extra host/IP allowlists. Proxy `/api` from Vite to backend 8080, which stays loopback/Compose-internal; test backend 8081 also stays internal. Record the current private origin in ignored `.runtime/`. G002 verifies access and HMR from the owner's device.
4. Direct HTTP development access is approved for real application workflows, including authentication, administration, collection management, private test-corpus ingestion/inspection, viewers, HITL, model endpoint configuration/testing and agent workflows. Preserve normal application authentication, authorization, collection boundaries, confidentiality, secret handling and integrity. Development-only cookie/transport configuration may support HTTP but must be explicit and must not silently become production defaults. Never expose credentials or corpus files through Git, Docker contexts/images, static serving, browser bundles or logs. Production HTTPS and deployment exposure/hardening are release requirements, not prerequisites for ordinary development. LAN access does not confer product authorization. No additional network access restrictions are required absent a concrete engineering need.
5. Keep `model-endpoints.example.json` disabled and non-secret. Local JSON is seed input only; secrets remain in the local env file/approved secret manager and are loaded only through an explicit trusted process mechanism. File presence never imports, enables or overwrites product records. Phase 1 owns explicit validated import and enablement.
6. Shortlist Mantine/MUI, TanStack Table/AG Grid Community, Cytoscape/Sigma and optional form/code/PDF tools for G003. Select no shared UI system here. Leave queue, identity/session, gateway, job/event, parser, data API and agent runtime contracts to their research gates.

## Rationale and alternatives

Python covers the API and the leading parser/agent-runtime candidates in one backend ecosystem. React/Vite fits the dedicated Node runtime and gives the requested direct browser preview and HMR. A TypeScript-only backend is technically viable, but the Docling candidate would still require a Python process. The direct LAN Vite route follows the owner's explicit preference and avoids a browser-side tunnel setup. Exposing backend or stateful service ports is unnecessary because the frontend proxy can serve API requests on one origin.

The G000-approved PostgreSQL, per-collection ArcadeDB and analytical ClickHouse ownership is unchanged. Valkey remains a test candidate only; PostgreSQL-first dispatch remains the investigation baseline. `asyncpg` remains the approved G002 PostgreSQL driver. LGPL dependencies, including `psycopg`, may be considered where their obligations can be met; revisit driver requirements only when later engineering (including LangGraph persistence) justifies it.

## Consequences and limitations

- Development preview uses owner-approved HTTP on the private LAN, including authenticated and confidential development workflows. Preserve product security guarantees; make any HTTP-specific cookie/transport settings explicitly development-only. Production HTTPS and deployment hardening remain release gates.
- Vite interface binding needs validation against the actual private interface and browser origin. Owner-device reachability and HMR are not yet tested; they are G002 acceptance checks.
- Service image digests are registry index digests; G002 must confirm the amd64 child digest during pull. No image was pulled here.
- ClickHouse x86-64-v3 CPU support, total resource limits, transitive license scans and service readiness remain to verify.
- ArcadeDB capabilities are not accepted from release metadata; G005/R01 and G006/R02 must probe the pinned release. Separate volumes across ArcadeDB pins because upgrade direction is not reversible.
- Docling's standard extras have a multi-GB footprint and model-license implications; parser choice remains for R04/R05.
- TypeScript 7 ecosystem compatibility, LangGraph checkpoint durability, queue behavior, APIs, identity, authorization and data contracts remain unverified and unfrozen. Before persistent control-plane schemas/migrations, evaluate established PostgreSQL access and migration tooling, including SQLAlchemy Core/ORM and Alembic. Before ingestion requires object storage, resolve a dedicated backend gate that includes a managed filesystem adapter behind a stable interface and proportionate service alternatives.

## Owner decision

The owner approved the stack/service pins on 2026-12-11 and subsequently clarified trusted-LAN HTTP development scope and licensing policy. G001 remains complete. G002 starts from the latest integrated documentation-closure commit in a fresh session; this session leaves G002 unstarted.
