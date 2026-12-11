# ADR-0002 — G001 stack and LAN preview

- **Status:** Accepted by owner on 2026-12-11. G001 research is complete; owner-device browser/HMR verification is an implementation acceptance check for G002.
- **Date:** 2026-12-11
- **Scope:** G002 boot/runtime, early integration services, endpoint seed loading, and owner browser preview only
- **Baseline:** `d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30`; researched from integrated `main` at `b960a5f2a52b641dbb52dfb0b685afdfe5d97db2`
- **Evidence:** [G001 R12 report](../research/G001-R12-ENVIRONMENT-EVIDENCE.md)

## Context

G002 needs a minimal maintainable runtime for a Python document-processing and provisional agent ecosystem, plus the already accepted PostgreSQL/ArcadeDB/ClickHouse services. The dedicated host has Python 3.12.3, Node 24.23.0, Docker Engine 29.10.1 / Compose 5.8.1, 12 logical CPUs, 23 GiB RAM and 333 GB free disk. The four approved app ports are unoccupied. Effective Docker root-context exclusion was already verified with synthetic sentinels by G000 C5.

The owner explicitly approved opening the Vite preview endpoints to the local LAN and prefers direct LAN browser access. This approval covers the frontend preview ports 5173/5174; it does not authorize public Internet exposure or LAN publication of backend, database, queue or object-service ports.

## Accepted decisions

1. Use CPython 3.12.16 with FastAPI 0.167.0, Uvicorn 0.56.0 and Pydantic 2.14.4 for the initial backend. Use React 19.3.1, Vite 8.4.2 and TypeScript 5.9.3 for the frontend. Start with asyncpg 0.32.0 for PostgreSQL access. G002 verifies the accepted pins with a smoke/build check.
2. Pin G002 services by exact image tag and captured digest: PostgreSQL 18.7 Alpine 3.24, ArcadeDB 26.12.1 JVM, ClickHouse 26.11.16.15, and optional Valkey 9.2.2 Alpine behind an isolated opt-in profile. The exact image references/digests and constraints are in the evidence report. No database or queue port is published to the host/LAN.
3. Bind development Vite on 5173 and isolated test Vite on 5174 to the agreed private LAN interface. Set strict ports and same-origin HMR. Vite permits IP Host headers by default; if a private DNS alias is used, allow only that exact host and never set `allowedHosts: true`. Proxy `/api` from Vite to backend 8080, which stays loopback/Compose-internal; test backend 8081 also stays internal. Record the current private origin in ignored `.runtime/`. The owner will verify access and HMR from their device in G002.
4. The preview may be unauthenticated until application authentication is implemented. Until then, its content stays synthetic/public and contains no credentials, private corpus, confidential collections or live endpoint interactions. LAN availability does not confer product authorization. Do not add a separate proxy, VPN, DNS service or TLS listener. If host firewall configuration is needed, limit it to the approved frontend ports 5173/5174 on the trusted LAN.
5. Keep `model-endpoints.example.json` disabled and non-secret. Local JSON is seed input only; secrets remain in the local env file/approved secret manager and are loaded only through an explicit trusted process mechanism. File presence never imports, enables or overwrites product records. Phase 1 owns explicit validated import and enablement.
6. Shortlist Mantine/MUI, TanStack Table/AG Grid Community, Cytoscape/Sigma and optional form/code/PDF tools for G003. Select no shared UI system here. Leave queue, identity/session, gateway, job/event, parser, data API and agent runtime contracts to their research gates.

## Rationale and alternatives

Python covers the API and the leading parser/agent-runtime candidates in one backend ecosystem. React/Vite fits the dedicated Node runtime and gives the requested direct browser preview and HMR. A TypeScript-only backend is technically viable, but the Docling candidate would still require a Python process. The direct LAN Vite route follows the owner's explicit preference and avoids a browser-side tunnel setup. Exposing backend or stateful service ports is unnecessary because the frontend proxy can serve API requests on one origin.

The G000-approved PostgreSQL, per-collection ArcadeDB and analytical ClickHouse ownership is unchanged. Valkey remains a test candidate only; PostgreSQL-first dispatch remains the investigation baseline. `psycopg` is LGPL-3.0-only and required by the LangGraph PostgreSQL checkpointer candidate, so it is excluded from G002 pending R15 license review; asyncpg is the accepted MIT-compatible app driver.

## Consequences and limitations

- LAN preview uses HTTP unless a later approved TLS arrangement is added. Do not transmit secrets or confidential data through it. Product login/session and Secure-cookie behavior must be resolved before confidential browser workflows; G011 must account for the preview transport rather than silently weakening production settings.
- Vite interface binding needs validation against the actual private interface and browser origin. Owner-device reachability and HMR are not yet tested; they are G002 acceptance checks.
- Service image digests are registry index digests; G002 must confirm the amd64 child digest during pull. No image was pulled here.
- ClickHouse x86-64-v3 CPU support, total resource limits, transitive license scans and service readiness remain to verify.
- ArcadeDB capabilities are not accepted from release metadata; G005/R01 and G006/R02 must probe the pinned release. Separate volumes across ArcadeDB pins because upgrade direction is not reversible.
- Docling's standard extras have a multi-GB footprint and model-license implications; parser choice remains for R04/R05.
- TypeScript 7 ecosystem compatibility, LangGraph checkpoint durability, queue behavior, APIs, identity, authorization and data contracts remain unverified and unfrozen.

## Owner decision

The owner approved the stack/service pins and LAN preview scope on 2026-12-11. G002 may start from the integrated G001 decision commit in a fresh session; this session leaves G002 unstarted.
