# G001 / R12 environment and stack evidence

Historical environment evidence. ADR-0007 supersedes the former UI shortlist/delivery directives; current component decisions belong to actual consumer tasks. Do not treat this report as an activation plan.

**Evidence date:** 2026-12-11

**Decision state:** accepted by owner on 2026-12-11

**Checkout:** `main` at `b960a5f2a52b641dbb52dfb0b685afdfe5d97db2`; clean before this report

**Dependency baseline:** `d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30`

This supports only the minimal G002 development environment and initial bounded probes. The recommendations and LAN preview scope were approved by the owner on 2026-12-11. No application code, product endpoint, credential, private corpus content, or global Codex configuration was touched.

## Owner clarification after G001 acceptance

The following owner clarification supersedes any narrower proposed preview constraint in this historical research record: direct HTTP access to frontend ports 5173/5174 over the trusted home LAN is approved for ordinary application development and testing, including authentication and private-corpus workflows. No TLS, proxy, tunnel, VPN, private DNS, additional firewall rules or IP allowlists are prerequisites. G002 must verify actual owner-device reachability and HMR. Preserve product security guarantees and keep any HTTP-specific cookie/transport settings explicitly development-only; production HTTPS and deployment hardening remain release requirements. Backend/stateful ports remain internal by default. This clarification does not change recorded G001 measurements or reopen its research.

## Baseline reconciliation

`git rev-parse d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30` returned the full SHA recorded by G001. `git merge-base HEAD d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30` returned the same SHA, and Git history places it in current `main` ancestry. The goal's note that latest `main` adds “only the closure metadata” is imprecise: descendants include `816f471` (G000 review closure), `0a1c11a` (pins the baseline SHA), and `b960a5f` (clarifies endpoint secret loading). Their net changes after the dependency baseline are documentation only, including the C5 evidence and endpoint-bootstrap clarification. No dependency or implementation changes intervene. Work therefore started from latest integrated `main`, retaining `d0a0fad…` as the exact planning/dependency baseline.

## Local capability inventory

Read-only inspection; no application services started, no process stopped, no endpoint probed, no secret or corpus content opened.

| Check | Command / observation | Result |
|---|---|---|
| Git | `git status --short --branch`; `git rev-parse HEAD`; `git merge-base HEAD d0a0fad…` | `main`, initially clean; HEAD `b960a5f…`; exact baseline ancestor verified |
| Host | `lscpu`, `free -h`, `df -h /`, GPU inventory | AMD Ryzen 7 5700X, 12 logical CPUs; 23 GiB RAM (19 GiB available at inspection); 333 GB free on `/`; no GPU |
| Runtimes | `node --version`; `npm --version`; `python3 --version`; `uv --version`; `codex --version` | Node 24.23.0, npm 12.1.0, Python 3.12.3, uv 0.13.12, Codex CLI 0.177.1 |
| Docker | `docker version --format '{{.Server.Version}}'`; `docker compose version` | Engine 29.10.1; Compose v5.8.1; harmless read-only PATH-alias warning; both commands exited successfully |
| Fixed ports | `ss -ltnp`; targeted ownership checks for 5173, 8080, 5174, 8081 | No listeners on agreed ports; nothing stopped |
| Protected paths | `git check-ignore -v test-corpus test-corpus-results config/model-endpoints.local.env config/model-endpoints.local.json` | All four match explicit ignore rules |
| Tracking | `git ls-files --error-unmatch test-corpus test-corpus-results config/model-endpoints.local.env config/model-endpoints.local.json` | Nonzero as expected; none is tracked. Corpus contents were not read. |
| Routing | Inspected merged CLI and agent alias/effort metadata with credentials redacted | Max research, Flash implementation, Luna QA, Terra UX and Sol escalation routes match docs/15. No global setting changed. |
| SSH prerequisite | `ss -ltnp` | SSH daemon listens; no SSH tunnel is proposed after the owner's LAN direction. |

RAM is a point-in-time observation, not a reservation. The x86 host must support ClickHouse's x86-64-v3/AVX2 requirement; CPU flags were not recorded and G002 must confirm them. No local inference capacity is assumed.

## Accepted minimal application stack

| Layer | Accepted starting pin | Basis and limits |
|---|---|---|
| Backend runtime | CPython 3.12.16 | Compatible with candidates below; security-supported through 2028-10-31 per Python lifecycle metadata. Host has 3.12.3; G002 may provision the patch pin. |
| API server | FastAPI 0.167.0, Uvicorn 0.56.0, Pydantic 2.14.4 | PyPI metadata reports Python 3.12 compatibility; licenses MIT, BSD-3-Clause, MIT. Runtime behavior/API contracts remain open. |
| Frontend | React 19.3.1, Vite 8.4.2, TypeScript 5.9.3 (conservative proposed pin) | MIT, MIT, Apache-2.0. Vite supports Node `^20.19.0 || >=22.12.0`; installed Node 24.23.0 fits. TypeScript 7.0.2 is available but its plugin ecosystem was not verified; G002 should build-probe the proposed 5.9 baseline. |
| Initial PostgreSQL driver | asyncpg 0.32.0 | Apache-2.0; Python 3.12 compatible. Avoids adding LGPL psycopg to G002. |

Python FastAPI plus React/Vite is the smallest coherent fit: Python also hosts the current Docling parser candidate and provisional Python LangGraph candidate, avoiding a second runtime boundary. A TypeScript-only backend is viable, but still needs a Python extraction service for Docling. No production API, schema, identity/session or agent-runtime contract is chosen.

## Accepted G002 service pins

Digests are Docker Hub multi-platform index digests captured from registry metadata on 2026-12-11. No images were pulled. G002 must verify the linux/amd64 child digest during pull. Use exact tag and digest together; do not silently substitute if the registry result changes. The PostgreSQL `18.7-alpine` alias had a different index digest in the registry snapshot, so the proposed image names the explicit `alpine3.24` variant.

| Service | Proposed image reference | License and compatibility |
|---|---|---|
| PostgreSQL | `postgres:18.7-alpine3.24@sha256:ac1095d3d8f13389d89c7e136adc59e9052b550bb5be1cd5f32348e81502a35a` | PostgreSQL License. Supported 18 series chosen over newly released 19.0. Control state; no public host port. |
| ArcadeDB | `arcadedata/arcadedb:26.12.1@sha256:6d1f66511614d59c8d696963eefb6be176bc65d23986df2c66d99871c02f4892` | Apache-2.0; release dated 2026-12-08, matching G005's first candidate. JVM service. R01/R02 own capability verification. Release notes report a one-way DB upgrade boundary; never reuse database volumes across version pins. `latest` is a snapshot and must not be used. |
| ClickHouse | `clickhouse/clickhouse-server:26.11.16.15@sha256:c022323edbf6b5ca624226ba3f8b0aa7065ad8ce7ff907f9c66e61c0e7982e5d` | Apache-2.0; stable release published 2026-12-10. Requires x86-64-v3 on amd64. Candidate driver `clickhouse-connect==1.14.0` is Apache-2.0 and supports Python `>=3.10,<3.16`; R03 owns semantic probes. |
| Valkey (optional isolated test candidate) | `valkey/valkey:9.2.2-alpine@sha256:ae04a5023e8dcdcf6aee74542ca38e1e55769bad888e7b2fb99c232b6a63b21a` | BSD-3-Clause; release dated 2026-12-09. Optional G002 profile only; does not decide dispatch. G007/R08 compares against PostgreSQL-first. |

Captured linux/amd64 child manifest digests, in the same row order: PostgreSQL `sha256:21972f924ebcc8ab732377382b38f1c8e192ec060c4a6e52fe6f593ee9b52272`; ArcadeDB `sha256:2356c943487b452e83413c251dc8e8fa8e2c1222243f01f4950360a40158fe6e`; ClickHouse `sha256:262e17d74660bc99d5cef9d12f187d201571f11e96b17ba5de75f15dff54108d`; Valkey `sha256:f5b61579b758a1fbaba19e06b7d75159a3ef280a7a856d3018aa11fab34447eb`. G002 must confirm the selected platform digest when pulling.

PostgreSQL 18.7 is the mature supported line; 19.0 is newly released and unnecessary for the bounded control-plane baseline. No alternate graph or analytics engine was compared, respecting the founding invariant.

### Driver and later-runtime compatibility

- PostgreSQL app access can begin with asyncpg 0.32.0 (Apache-2.0). `psycopg` 3.3.10 is LGPL-3.0-only per its license file; LangGraph's Postgres checkpointer requires psycopg >=3.2 and psycopg-pool >=3.2. This is not rejected, but needs project license sign-off before R15 makes it a product dependency. Do not add a checkpointer in G002.
- LangGraph 1.3.2 and `langgraph-checkpoint-postgres` 3.3.0 support Python >=3.11 and the observed PostgreSQL-driver versions. D33 stays provisional; R15 must validate checkpoint/replay, effects, concurrent resume, local endpoint compatibility and licensing.
- Docling 2.158.0 is a Python/MIT candidate, but its standard extras pull PyTorch/torchvision and model downloads, creating a multi-GB install/cache footprint. No install or parse probe was run. Defer parser choice, extras, model licensing and resource measurements to R04/R05; Docling is not a G002 prerequisite.
- Apache Tika 4.3.0 is an Apache-2.0 parser-service alternative, but adds a JVM boundary and does not resolve R04/R05 corpus quality requirements. No parser is selected here.

## Preview, process ownership and ports

**G001 proposal (clarified by the owner after acceptance):** expose Vite directly over HTTP on the trusted home LAN at 5173 (development) and 5174 (isolated test), with `strictPort=true` and same-origin HMR. Direct HTTP is approved for ordinary application development/testing, including authenticated flows and private-corpus workflows. Binding to `0.0.0.0` or the appropriate LAN interface is acceptable; no Host/IP allowlist or other extra network restriction is required absent concrete need. Vite proxies `/api` to backend 8080; backend and stateful services remain internal by default. Application authorization and confidentiality remain required. Development-specific HTTP cookie/transport settings must not become production defaults; production HTTPS/hardening is a release gate. G001 did not verify owner-device reachability or HMR; G002 owns that acceptance.

| Role | Port | Proposed binding |
|---|---:|---|
| Dev frontend | 5173 | `0.0.0.0` or appropriate LAN interface; Vite strict port |
| Dev backend | 8080 | Loopback or Compose-internal; same-origin proxy |
| Isolated test frontend | 5174 | `0.0.0.0` or appropriate LAN interface when needed; isolated test state |
| Isolated test backend | 8081 | Loopback or test-network internal |

No database, queue or object-service host port is published. G002 records the active LAN address/origin in local `.runtime/`, uses owned managed processes, and verifies browser access and HMR from the owner's device. Network reachability and HMR were NOT RUN in G001. Do not choose a fallback port or expose backend/data services to work around an implementation defect. Product authentication and authorization apply to actual workflows; the approved HTTP transport does not authorize exposing credentials in browser bundles, static files or logs.

## Endpoint bootstrap convention

1. `config/model-endpoints.example.json` remains disabled, non-secret template input. An operator may copy it to `config/model-endpoints.local.json` and fill endpoint metadata locally.
2. Keep secret values only in `config/model-endpoints.local.env` (or an already approved secret manager), referenced by environment variable name in JSON. Do not print or commit values.
3. G002 may pass that optional env file explicitly to the managed backend via Compose `env_file`; do not source it as shell code or assume it is loaded merely because it exists. Exclude both local files from build contexts.
4. File presence does not create, enable or overwrite product endpoint records. No automatic startup import. Phase 1 owns validated explicit import, conflict preview, idempotency and admin enablement under docs/16.

This is a bootstrap convention, not a product configuration contract or real endpoint probe. No credentials were opened, generated or tested.

## Build context and private data

G001 changes no context or ignore rule, so accepted G000 C5 evidence applies without rerun: Docker Engine 29.10.1 / BuildKit built a scratch Dockerfile with `COPY . /context/` and exported a temporary synthetic root-context fixture. Six protected-path sentinels plus a public control were used; updated rules exported only the public control (1/7), while original rules exported two `config/*.local.env` sentinels plus the control (3/7). The actual checkout and real private files were outside the fixture. Sources: `docs/execution/INDEX.md` G000 closure evidence, `.dockerignore`, `docs/execution/G000-ARCHITECTURE-REVIEW.md` C5.

This verifies current root ignore rules for synthetic data, not future Dockerfiles, alternate contexts, Compose bind mounts or packaging. G002 must preserve the rules and inspect every actual build context. Current `.dockerignore` excludes `test-corpus`, `test-corpus-results`, `.env*`, `config/*.local.json`, `config/*.local.env`, `.git`, `node_modules` and `.runtime`.

## UI shortlist for G003 / R11

Candidates only; G003 evaluates workflow, accessibility, responsive behavior, licensing and actual rendered fit before selecting a shared component system.

| Area | Candidates | License / limit |
|---|---|---|
| Component core | Mantine 9.9.1; MUI 9.6.0 | MIT. MUI includes Emotion/pigment-css peer dependencies. |
| Tables | TanStack Table 9.3.1 + Virtual 3.14.34; AG Grid Community 37.0.0 | MIT; AG Grid Enterprise-only capabilities remain excluded absent separate approval. Complex report tables may need a semantic viewer. |
| Graph | Cytoscape.js 3.35.1; Sigma.js 4.0.6 | MIT; evaluate bounded neighborhood and keyboard/accessibility behavior. |
| Forms/code/PDF | `@rjsf/core` 6.11.1 (Apache-2.0), Monaco 0.58.0 (MIT), pdfjs-dist 6.5.438 (Apache-2.0) | Optional feature candidates, not G002 dependencies; verify transitive licenses and browser fit when used. |

## G001 acceptance status

| Criterion | Result |
|---|---|
| Dependency baseline reconciled; checkout clean before edits | PASS |
| Fixed app ports 5173/8080 and 5174/8081 free | PASS at inspection time |
| Protected endpoint/corpus paths ignored and untracked | PASS |
| Unchanged root build rules have effective synthetic C5 evidence | PASS, reused G000 result; no rerun needed |
| Exact G002 service pins and license/digest evidence recorded | PASS; owner approved these pins. Image pulls remain for G002. |
| One owner-accessible LAN preview is feasible | PASS for the bounded decision: the host's physical interface `enp6s18` was up with a default DHCP route, approved frontend ports are free, the owner authorized LAN access, and Vite supports binding to a specified interface address with same-origin WebSocket HMR. Actual owner-device reachability and HMR are NOT RUN and remain G002 acceptance checks. |
| Secret values in evidence | PASS: none read or recorded |

G001 decision research is complete and owner-approved. Runtime reachability/HMR remains unverified by design and belongs to G002's implementation acceptance. G002 was not started in this session.

## Negative findings and open decisions

- No app, Dockerfile, Compose file or package manifest exists; no stack/runtime smoke build has run.
- Fixed ports are free now, but this is point-in-time. G002 must recheck ownership and never choose fallback ports or stop an unknown process.
- Owner browser reachability and HMR are untested; SSH presence alone does not establish owner access.
- ClickHouse CPU feature support is unverified. Service pulls, full transitive license scans, actual resource ceilings and readiness probes have not run.
- At G001 time, `psycopg` LGPL-3.0 was flagged for review before the provisional LangGraph checkpointer choice. The owner later clarified that LGPL is permitted when obligations are met; do not treat it as categorically excluded or requiring special approval. G019 evaluates PostgreSQL driver/tooling compatibility where justified. TypeScript 7 compatibility is unverified; Docling standard-extra footprint/model-license implications are unmeasured.
- PostgreSQL-first dispatch remains the G000 baseline. Valkey is only an optional candidate. No queue, event, job, session, API, identity or storage contract is selected.
- No secrets, private corpus data, product endpoints or global Codex configuration values were disclosed or used.

## Reproducible research sources and commands

Retrieved 2026-12-11. Public registry responses were preserved in `/tmp/g001-r12/` for the local handoff; these are not project artifacts. Re-run before G002 pulls because tags/manifests and patch versions can move.

```sh
git status --short --branch
git rev-parse HEAD
git rev-parse d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30
git merge-base HEAD d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30
docker version --format '{{.Server.Version}}'
docker compose version
ss -ltnp
git check-ignore -v test-corpus test-corpus-results config/model-endpoints.local.env config/model-endpoints.local.json
git ls-files --error-unmatch test-corpus test-corpus-results config/model-endpoints.local.env config/model-endpoints.local.json

# Registry metadata; inspect .digest and .images for linux/amd64
curl -fsS 'https://hub.docker.com/v2/repositories/library/postgres/tags/18.7-alpine3.24'
curl -fsS 'https://hub.docker.com/v2/repositories/arcadedata/arcadedb/tags/26.12.1'
curl -fsS 'https://hub.docker.com/v2/repositories/clickhouse/clickhouse-server/tags/26.11.16.15'
curl -fsS 'https://hub.docker.com/v2/repositories/valkey/valkey/tags/9.2.2-alpine'

# Pinned package JSON metadata
curl -fsS 'https://pypi.org/pypi/fastapi/0.167.0/json'
curl -fsS 'https://pypi.org/pypi/uvicorn/0.56.0/json'
curl -fsS 'https://pypi.org/pypi/pydantic/2.14.4/json'
curl -fsS 'https://pypi.org/pypi/asyncpg/0.32.0/json'
curl -fsS 'https://pypi.org/pypi/clickhouse-connect/1.14.0/json'
curl -fsS 'https://pypi.org/pypi/docling/2.158.0/json'
curl -fsS 'https://pypi.org/pypi/langgraph/1.3.2/json'
curl -fsS 'https://pypi.org/pypi/langgraph-checkpoint-postgres/3.3.0/json'
curl -fsS 'https://registry.npmjs.org/react/19.3.1'
curl -fsS 'https://registry.npmjs.org/vite/8.4.2'
curl -fsS 'https://registry.npmjs.org/typescript/5.9.3'
curl -fsS 'https://endoflife.date/api/python.json'
```

Primary sources: [PostgreSQL versioning](https://www.postgresql.org/support/versioning/), [Postgres images](https://hub.docker.com/_/postgres), [ArcadeDB 26.12.1 release](https://github.com/ArcadeData/arcadedb/releases/tag/26.12.1), [ArcadeDB Docker docs](https://docs.arcadedb.com/arcadedb/how-to/operations/docker), [ClickHouse 26.11.16.15 stable release](https://github.com/ClickHouse/ClickHouse/releases/tag/v26.11.16.15-stable), [ClickHouse images](https://hub.docker.com/r/clickhouse/clickhouse-server/tags), [Valkey 9.2.2 release](https://github.com/valkey-io/valkey/releases/tag/9.2.2), [Python 3.12 lifecycle](https://endoflife.date/python), [FastAPI metadata](https://pypi.org/project/fastapi/), [Vite requirements](https://vite.dev/guide/), [Vite 8 server host/strictPort/HMR options](https://v8.vite.dev/config/server-options.md), [LangGraph](https://pypi.org/project/langgraph/), [LangGraph Postgres checkpointer](https://pypi.org/project/langgraph-checkpoint-postgres/), [Docling](https://pypi.org/project/docling/), [Docling license](https://github.com/docling-project/docling/blob/main/LICENSE).

## Exact prerequisites for G002

G002 starts from the integrated G001 decision commit. Its plan must:

1. Pin CPython 3.12.16, FastAPI 0.167.0/Uvicorn 0.56.0/Pydantic 2.14.4, React 19.3.1/Vite 8.4.2 and the owner-accepted TypeScript pin; run a minimal build/start smoke check.
2. Pull only the accepted PostgreSQL 18.7, ArcadeDB 26.12.1 and ClickHouse 26.11.16.15 images; verify amd64 child digests/licenses. Add Valkey 9.2.2 only behind an explicit isolated optional profile. No database or queue port is public.
3. Confirm ClickHouse CPU support; test service readiness; record resource limits and observe combined memory/disk. No product probes.
4. Preserve ports 5173/8080 and 5174/8081 with strict no-fallback behavior, managed project-owned process records, isolated test volumes/project name and one healthy dev preview.
5. Bind Vite to `0.0.0.0` or the appropriate LAN interface on the approved fixed ports; verify owner-device browser access, login origin and HMR in G002. No added firewall rule or Host/IP allowlist is a prerequisite.
6. Preserve root exclusions and prove effective contexts with synthetic sentinels for every actual G002 build context. Never include local endpoint files or private corpus.
7. Treat `model-endpoints.local.json` as seed input only; load its env file only through an explicit trusted process loader. No startup import, activation, real credentials or endpoint calls.
8. Leave shared component selection to G003/R11 and parser/runtime/queue/API/identity contracts to their research goals. `asyncpg` remains approved for G002; LGPL libraries may be used when obligations are met, and driver reassessment belongs to justified later engineering such as LangGraph persistence.

G001 is complete after owner approval. G002 remains proposed and was not started in this session.
