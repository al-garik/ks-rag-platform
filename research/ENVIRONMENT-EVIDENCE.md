# Environment evidence — accepted stack and versions

Registry/documentation evidence collected 2026-12-11; actual managed environment and owner preview tests are recorded in [ledger](../docs/execution/INDEX.md). Current [operating baseline](../decisions/BASELINE.md) and actual lockfiles/Compose own selections. No new runtime tests performed by this document revision.

## Accepted minimal application stack

| Layer | Accepted starting pin | Basis and limits |
|---|---|---|
| Backend runtime | CPython 3.12.16 | Compatible with candidates below; security-supported through 2028-10-31 per Python lifecycle metadata. Host has 3.12.3; the managed environment may provision the patch pin. |
| API server | FastAPI 0.167.0, Uvicorn 0.56.0, Pydantic 2.14.4 | PyPI metadata reports Python 3.12 compatibility; licenses MIT, BSD-3-Clause, MIT. Runtime behavior/API contracts remain open. |
| Frontend | React 19.3.1, Vite 8.4.2, TypeScript 5.9.3 (conservative proposed pin) | MIT, MIT, Apache-2.0. Vite supports Node `^20.19.0 || >=22.12.0`; installed Node 24.23.0 fits. TypeScript 7.0.2 is available but its plugin ecosystem was not verified; the managed environment should build-probe the proposed 5.9 baseline. |
| Initial PostgreSQL driver | asyncpg 0.32.0 | Apache-2.0; Python 3.12 compatible. Avoids adding LGPL psycopg to the managed environment. |

Python FastAPI plus React/Vite is the smallest coherent fit: Python also hosts the current Docling parser candidate and provisional Python LangGraph candidate, avoiding a second runtime boundary. A TypeScript-only backend is viable, but still needs a Python extraction service for Docling. No production API, schema, identity/session or agent-runtime contract is chosen.

## Accepted the managed environment service pins

Digests are Docker Hub multi-platform index digests captured from registry metadata on 2026-12-11. Registry snapshot only; verify actual platform digest against running image. Use exact tag and digest together; do not silently substitute if the registry result changes. The PostgreSQL `18.7-alpine` alias had a different index digest in the registry snapshot, so the proposed image names the explicit `alpine3.24` variant.

| Service | Proposed image reference | License and compatibility |
|---|---|---|
| PostgreSQL | `postgres:18.7-alpine3.24@sha256:ac1095d3d8f13389d89c7e136adc59e9052b550bb5be1cd5f32348e81502a35a` | PostgreSQL License. Supported 18 series chosen over newly released 19.0. Control state; no public host port. |
| ArcadeDB | `arcadedata/arcadedb:26.12.1@sha256:6d1f66511614d59c8d696963eefb6be176bc65d23986df2c66d99871c02f4892` | Apache-2.0; release dated 2026-12-08, matching the initial candidate. JVM service. R01/R02 own capability verification. Release notes report a one-way DB upgrade boundary; never reuse database volumes across version pins. `latest` is a snapshot and must not be used. |
| ClickHouse | `clickhouse/clickhouse-server:26.11.16.15@sha256:c022323edbf6b5ca624226ba3f8b0aa7065ad8ce7ff907f9c66e61c0e7982e5d` | Apache-2.0; stable release published 2026-12-10. Requires x86-64-v3 on amd64. Candidate driver `clickhouse-connect==1.14.0` is Apache-2.0 and supports Python `>=3.10,<3.16`; R03 owns semantic probes. |
| Valkey (optional isolated test candidate) | `valkey/valkey:9.2.2-alpine@sha256:ae04a5023e8dcdcf6aee74542ca38e1e55769bad888e7b2fb99c232b6a63b21a` | BSD-3-Clause; release dated 2026-12-09. Optional the managed environment profile only; does not decide dispatch. R08 compares against PostgreSQL-first. |

Captured linux/amd64 child manifest digests, in the same row order: PostgreSQL `sha256:21972f924ebcc8ab732377382b38f1c8e192ec060c4a6e52fe6f593ee9b52272`; ArcadeDB `sha256:2356c943487b452e83413c251dc8e8fa8e2c1222243f01f4950360a40158fe6e`; ClickHouse `sha256:262e17d74660bc99d5cef9d12f187d201571f11e96b17ba5de75f15dff54108d`; Valkey `sha256:f5b61579b758a1fbaba19e06b7d75159a3ef280a7a856d3018aa11fab34447eb`. Verify selected platform digest when pulling.

PostgreSQL 18.7 is the mature supported line; 19.0 is newly released and unnecessary for the bounded control-plane baseline. No alternate graph or analytics engine was compared, respecting the founding invariant.

### Driver and later-runtime compatibility

- PostgreSQL app access can begin with asyncpg 0.32.0 (Apache-2.0). `psycopg` 3.3.10 is LGPL-3.0-only per its license file; LangGraph's Postgres checkpointer requires psycopg >=3.2 and psycopg-pool >=3.2. This is not rejected, but needs project license sign-off before R15 makes it a product dependency. Do not add a checkpointer in the managed environment.
- LangGraph 1.3.2 and `langgraph-checkpoint-postgres` 3.3.0 support Python >=3.11 and the observed PostgreSQL-driver versions. D33 stays provisional; R15 must validate checkpoint/replay, effects, concurrent resume, local endpoint compatibility and licensing.
- Docling 2.158.0 is a Python/MIT candidate, but its standard extras pull PyTorch/torchvision and model downloads, creating a multi-GB install/cache footprint. No install or parse probe was run. Defer parser choice, extras, model licensing and resource measurements to R04/R05; Docling is not a the managed environment prerequisite.
- Apache Tika 4.3.0 is an Apache-2.0 parser-service alternative, but adds a JVM boundary and does not resolve R04/R05 corpus quality requirements. No parser is selected here.

Recorded actual platform check: PostgreSQL linux/amd64 child digest was `d85ae67fe12097155adffdb34affff847446a61d4a0a778179bc648324c1a1af` rather than the earlier registry snapshot; accepted parent index/tag unchanged. Host CPU supports ClickHouse x86-64-v3. Verify current actual versions/digests at the relevant experiment; never reuse an incompatible ArcadeDB volume.
