# G002 Managed Development Environment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a reproducible, safely managed local development/test environment with pinned services, hot reload, and one fixed-port LAN preview.

**Architecture:** Compose owns PostgreSQL, ArcadeDB, ClickHouse and opt-in Valkey; separate stable Compose project names and persistent volumes isolate test data from preview data. A small FastAPI/React application runs as verified process groups under a Python lifecycle wrapper that records ownership and logs in ignored `.runtime/`.

**Tech Stack:** CPython 3.12.16, uv, FastAPI 0.167.0, Uvicorn 0.56.0, Pydantic 2.14.4, asyncpg 0.32.0; Node 24, npm lockfile, React 19.3.1, Vite 8.4.2, TypeScript 5.9.3; Docker Compose pinned images from ADR-0002.

**Spec:** `docs/execution/goals/G002.md`; accepted architecture and pins: `decisions/ADR-0002-G001-STACK-AND-PREVIEW.md`; runtime: `docs/17-DEV-ENVIRONMENT.md`; protected inputs: `docs/16-TEST-ENDPOINTS.md`, `docs/18-PRIVATE-TEST-CORPUS.md`.

## Global Constraints

- Development and isolated test ports are exactly 5173/8080 and 5174/8081; strict bind failure, with no fallback.
- Vite binds to the LAN, proxies `/api` to a backend bound to loopback; database and queue ports are never published.
- PostgreSQL, ArcadeDB, ClickHouse and optional isolated Valkey image tags/digests match the accepted G001 evidence; verify linux/amd64 image identities.
- Python and Node dependencies are locked; CPython is pinned to 3.12.16.
- `.runtime/`, credentials, `test-corpus/` and `test-corpus-results/` stay ignored and outside image/build/browser artifacts and logs.
- Shutdown preserves named volumes and only stops runtime processes whose ownership is proven.
- Keep implementation limited to environment scaffolding; no product identity, schema, queue, model gateway or agent contracts.

## Review Focus

- A listener already owns an agreed port: fail with PID/command/port evidence; never kill or select another port.
- A stale ledger PID has been reused: verify process start time, command, checkout and process group before signaling.
- One service becomes ready after its peer but API/preview starts too early: gate launch on every required container health check and HTTP smoke.
- Test cleanup runs after failure or interruption: use traps/finally, stop only test-project resources, preserve test volumes.
- A dev/test Compose override accidentally shares a named volume or publishes a service port: assert effective Compose config and project separation.

---

### Task 1: Minimal pinned application and reproducible dependency locks

**Files:** `pyproject.toml`, `uv.lock`, `.python-version`, `backend/app/main.py`, `backend/tests/test_health.py`, `.node-version`, `.npmrc`, `package.json`, `package-lock.json`, `index.html`, `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/vite.config.ts`, `frontend/tsconfig.json`.

**Interfaces:** Backend exposes `GET /api/healthz` with JSON `{ "status": "ok" }`; Vite proxies `/api` to `127.0.0.1:8080` (test config accepts 8081) and serves the same-origin HMR websocket on the strict configured port.

- [x] Add failing backend health and frontend production-build smoke checks.
- [x] Pin CPython 3.12.16 and Node 24.23.0; lock accepted exact direct dependency pins and all transitive Python/Node dependencies; verify clean install and versions.
- [x] Implement the minimal backend health route and a small accessible environment-status page with no credentials or private data.
- [x] Run backend test, frontend build, Python import/version smoke, and lockfile consistency checks.

### Task 2: Pinned, ready, isolated service projects

**Files:** `compose.yaml`, `compose.test.yaml`, `.dockerignore`, `scripts/check-compose-config.py`.

**Interfaces:** `docker compose -p ks-rag-dev -f compose.yaml ...` is the persistent development project. `docker compose -p ks-rag-test -f compose.yaml -f compose.test.yaml ...` uses separate named test volumes and internal network. All required services have health checks. Valkey is available only through the explicit `queue-candidate` profile.

- [x] Add config-level assertions for exact images, no published stateful ports, separate project volume names, resource ceilings and optional Valkey profile.
- [x] Pull and verify accepted `linux/amd64` image child digests; record actual platform, CPU support and image licenses in the execution result.
- [x] Add service health checks and proportionate per-service memory/CPU caps based on current host capacity.
- [x] Verify `docker compose config` for both projects and wait for actual healthy services; prove test data volumes differ from dev volumes.
- [x] Confirm effective build context excludes local endpoint files and private corpus using only synthetic sentinels.

### Task 3: Safe lifecycle, ownership ledger, and test cleanup

**Files:** `scripts/dev.py`, root `Makefile`, `.gitignore`, `docs/17-DEV-ENVIRONMENT.md`.

**Interfaces:** `make dev-up|dev-status|dev-logs|dev-down|test-integration|test-e2e`; ledger `.runtime/ownership.json` records checkout, commit, PIDs/process groups/start identities, ports, log paths, Compose project and health. `dev-down` preserves volumes. Test commands use only `ks-rag-test` and always stop owned test processes without removing volumes.

- [x] Add automated lifecycle tests for idempotent up/status/down, occupied fixed port refusal, stale/reused PID refusal, ownership mismatch, signal cleanup and volume preservation.
- [x] Implement PID identity checks from `/proc`, command line, cwd, process start time and recorded process group before any signal.
- [x] Implement `dev-up` with strict port preflight, managed logs/process groups, Compose readiness, application HTTP readiness and ignored runtime origin recording.
- [x] Implement status/log/down and integration/e2e wrappers with failure-safe cleanup; no `down -v`, arbitrary port or broad process command.
- [x] Run lifecycle tests and manually exercise repeated up/status/down/up while confirming no child or port leak.

### Task 4: LAN browser, hot reload, evidence and independent acceptance

**Files:** `docs/execution/goals/G002.md`, `docs/execution/INDEX.md`, `docs/execution/reviews/G002/` (screenshots and review report), `.runtime/` (ignored live evidence).

- [x] Start exactly one healthy preview and record its URL in ignored `.runtime/`, interface, checkout, commit, service health, process identities and resource observations.
- [x] Verify from a real browser at desktop and mobile viewport: HTTP route, `/api/healthz`, console/network state, and frontend HMR after a source edit; verify backend reload after a backend edit.
- [x] Test safe occupied-port behavior and test-project isolation/cleanup without disturbing preview data.
- [x] Obtain independent Luna code/QA review and Terra review of the rendered status UI; fix material findings and rerun affected checks.
- [x] Ask the owner to open the LAN URL from their device and confirm page plus HMR; record owner confirmation separately from local browser evidence.
- [ ] Update goal/index with exact commands, PASS/FAIL/BLOCKED/NOT RUN results, commit and remaining limitations; verify staged paths and secret/corpus exclusions before the reviewed integration commit.

## Activation

- Base commit: `b7f48b1094bce32860e8491700d0bd9116ab4142` (`main`, clean).
- Initial observed state: agreed app ports free; Docker Engine `29.10.1`; Compose `5.8.1`.
- Acceptance commands: `uv run --locked pytest`, `npm ci && npm run build`, `make check-compose`, `make test-lifecycle`, `make dev-up`, `make dev-status`, `make dev-logs`, `make dev-down`, `make test-integration`, `make test-e2e`.
- Expected outcomes: checks exit zero; dev status reports all required services and both app processes healthy at 5173/8080; test runs only on 5174/8081 plus isolated project; down leaves volumes and releases owned app ports; preview remains running after acceptance.

## Execution results — 2026-12-11

- `make check-compose`: PASS. Both projects use internal networks and distinct named volumes; all image, healthcheck, fixed-resource, optional-Valkey and synthetic build-context checks pass. ClickHouse is capped at 2 GiB per project to keep simultaneous dev/test ceilings below two-thirds of current host RAM.
- Clean dependency reproduction: `uv sync --locked` and `npm ci` completed; Python 3.12.16 and Node v24.23.0 verified before post-install build and config checks.
- `make test-lifecycle`: PASS, 16 tests, including reused/missing group-leader refusal, occupied fixed-port refusal, actual listener detection, partial-ledger rejection, volume-preserving down and descendant cleanup.
- `uv run --locked --directory backend pytest`: PASS, 3 backend tests. `npm run test:config`: PASS, 3 tests. `npm run build`: PASS. `make test-integration`: PASS, 19 tests on isolated `ks-rag-test`; `make test-e2e`: PASS, 2 same-origin test preview smoke checks. One Starlette/httpx deprecation warning remains in the test stack.
- Browser evidence is in `docs/execution/reviews/G002/`. The 390 px layout has no horizontal overflow. Frontend HMR updated the page after the responsive CSS fix; backend reload replaced its worker after a source edit. Reversed concurrent health responses retained the latest result in both orderings, and retry recovered.
- The independent code review findings were corrected: a mismatched process-group leader now blocks signaling; dev-up requires both app processes; multi-file Compose labels are read structurally; memory limits fit the current host; shutdown verifies agreed ports are released before clearing ownership. Lifecycle tests no longer write the live ownership ledger. The independent UX review's stale-response finding was corrected and its follow-up passed.
- Accepted manifest index digests were used. Pulled PostgreSQL linux/amd64 child digest differed from the G001 registry snapshot (`d85ae67fe12097155adffdb34affff847446a61d4a0a778179bc648324c1a1af` vs recorded `21972f924ebcc8ab732377382b38f1c8e192ec060c4a6e52fe6f593ee9b52272`); the accepted parent index digest and pinned tag are unchanged. Other pulled image child digests matched G001 evidence. CPU is x86_64 with ClickHouse's required x86-64-v3 feature set. Service licenses remain those recorded in the G001 R12 evidence: PostgreSQL License, ArcadeDB/ClickHouse Apache-2.0, Valkey BSD-3-Clause.
- **Owner-device check: PENDING.** Local browser and LAN-bound listener checks pass; owner confirmation of reachability and HMR is still required before G002 can be marked accepted. The preview remains running at the ignored runtime origin; open it from a device on the same LAN and confirm the page shows `Backend health: OK`, then keep the tab open while making a harmless edit in `frontend/src/styles.css` to verify HMR.
