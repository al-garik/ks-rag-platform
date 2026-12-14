# Execution ledger

[Roadmap](../12-ROADMAP.md) owns order; [CURRENT](CURRENT.md) owns the only task to activate. This ledger records actual outcomes, not a second plan.

| Outcome | State and evidence |
|---|---|
| Product and technical direction | Accepted requirements in [decisions](../DECISIONS.md), [foundation](../../FOUNDATION.md) and [operating baseline](../../decisions/BASELINE.md). No runtime knowledge/agent gate passed. |
| Managed development environment | Accepted at `12b2b720522da0b5c568f1d99a560a1da19eb165`; actual owner-device LAN preview/HMR verified. Technical evidence below. |
| Current application scaffold | Integrated at `6e7bc0c63562ccb944f017864decf69ede9e7fbd`, documented in `44d420414ce562b59663a66c642f66aaed0b9899`. Health scaffold only; no visual/product acceptance. |
| S00.1 | Consolidation integration authorized 2026-12-14; actual local engineering verification pending. Private corpus availability and safety checks pending locally. |
| S01 onward | Planned, no new gates passed. |

## Verified technical baseline (recorded 2026-12-11–14)

The managed runtime uses fixed owner preview `http://192.168.1.12:5173`, backend 8080, isolated test frontend/backend 5174/8081. Owner confirmed live page and HMR from another LAN device. Build, fixed-port configuration, Compose, process ownership/lifecycle, backend integration and isolated E2E checks passed in the integrated baseline. At the application scaffold integration, all four services and backend health were reported healthy, with one upstream Starlette/httpx deprecation warning. The health timeout lacks a direct UI regression test. These are historical observed technical results, not a fresh runtime check in this documentation revision.

Synthetic actual Docker-context export excluded all protected endpoint config/secrets/corpus/results sentinels (6) and retained public control (1). Repeat for materially changed build contexts. The actual corpus and credentials were not inspected by this check.

Original commands and observed results: `make check-compose`, `make test-lifecycle` (16), `uv run --locked --directory backend pytest` (3), `npm run test:config` (3), `npm run build`, `make test-integration` (19), `make test-e2e` (2) passed at the environment baseline. `uv sync --locked` and `npm ci` reproduced dependencies; actual Python 3.12.16 and Node 24.23.0. Test resources isolated from persistent dev volumes, routine down preserves volumes, no fallback ports. See [operating baseline](../../decisions/BASELINE.md) for accepted constraints. Full runtime storage/retrieval, identity, provider and agent acceptance remains pending.

## Progress records

After each accepted task append a compact row with task ID, integrated SHA, actual tests/evidence, limitations and owner decisions. Record PASS/FAIL/BLOCKED/NOT RUN honestly. Update CURRENT only after applicable acceptance and local integration.
