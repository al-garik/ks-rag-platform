# Execution ledger

[Roadmap](../12-ROADMAP.md) owns order; [CURRENT](CURRENT.md) owns the only task to activate. This ledger records actual outcomes, not a second plan.

| Outcome | State and evidence |
|---|---|
| Product and technical direction | Accepted requirements in [decisions](../DECISIONS.md), [foundation](../../FOUNDATION.md) and [operating baseline](../../decisions/BASELINE.md). No runtime knowledge/agent gate passed. |
| Managed development environment | Accepted at `12b2b720522da0b5c568f1d99a560a1da19eb165`; actual owner-device LAN preview/HMR verified. Technical evidence below. |
| Current application scaffold | Integrated at `6e7bc0c63562ccb944f017864decf69ede9e7fbd`, documented in `44d420414ce562b59663a66c642f66aaed0b9899`. Health scaffold only; no visual/product acceptance. |
| S00.1 | Owner accepted local engineering readiness on 2026-12-14. Verified base `ebfb86e93688f80fe37318f9e4cf217cf2f7cac1`. Lead tool continuation, five native roles, Exa/Context7/Playwright, managed preview, Compose, integration (19), E2E (2), and private corpus availability and exclusions passed. Evidence directory verified at `0700`. Live product endpoint checks and other deferred checks remain open. [Readiness record](S00.1-READINESS.md). |
| S01.1 | Accepted by owner on 2026-12-14. SQLAlchemy Core async 2.1.10 / asyncpg 0.32.0 / Alembic 1.20.1 selected. Focused proof passed, including with Python optimization enabled; full integration rerun passed (21 tests). Earlier process-group shutdown failure remains an unresolved, non-reproduced risk because the passing rerun did not establish its cause or fix. Integrated at `d0c4d6a3156fe4362133e058c5fb606415bc1884`. [Evidence](../../research/S01.1-POSTGRESQL-TOOLING.md), [ADR-0050](../../decisions/ADR-0050-postgresql-access-and-migrations.md). |
| S01.2 | Owner accepted on 2026-12-14. PostgreSQL transaction, pool, readiness and migration substrate, including the review fixes for unversioned databases and credential-safe connection failures. [Evidence](S01.2-POSTGRESQL-SUBSTRATE.md). |
| S01.3 | Owner accepted S01.3 completion on 2026-12-14; integrated upstream at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`. Owner accepted same-session Quality Engineer and Principal Reviewer role passes in lieu of separate independent attestations (not independent reviews). The canonical-key race evidence gap was corrected and six focused PostgreSQL probes passed. [Execution record](S01.3-EXTERNAL-REVIEW.md#owner-acceptance-of-s013-completion). S02.1 status and the D51 owner amendment are recorded in [CURRENT](CURRENT.md). |
| S02.1 | Owner accepted on 2026-12-14 at reviewed implementation `77df5fa185c7222c88db402dae0c02b35b739973`. Independent Quality and Principal follow-ups found no blocking defect. [Acceptance and evidence](S02.1-IDENTITY-REVIEW-HANDOFF.md#owner-acceptance-and-integration). |
| S02.2 | Owner accepted the live Workbench on 2026-12-14 after independent Quality, rendered UX and focused Principal review. Reviewed implementation `391fa7a37ca00b1cd0db815af378c93d275a086c`. [Acceptance and evidence](S02.2-WORKBENCH.md). |

## Carried-forward prerequisites

- **VM memory budget:** the [pre-S02.3 measurements](PRE-S02.3-FOLLOW-UPS.md#compose-memory-observation) supported the current concurrent workflow; the summed ceiling now produces an advisory warning. Preserve individual limits and reassess measured capacity for larger workloads or a different host.
- **S04.5** must use trusted credential loading and verify presence of required bearer credentials when testing the real local seed. S00.1 confirmed the env file exists and left its values unread.
- **S06.1** must establish the endpoint classification and egress policy. Every local seed endpoint currently declares `unverified`.
- **S06.5** must verify authorized live reachability, authentication where required, identity, chat and tool calling, dense embeddings, learned-sparse embeddings and reranking through the admitted Gateway. Live acceptance is blocked pending that evidence.
- **Corpus-consuming inference from S07 onward** requires an approved local runtime route for Confidential data. Applicable corpus tasks must establish fixture suitability and independent expected outcomes. [Declaration inventory](S00.1-READINESS.md#product-endpoint-declaration-inventory), [corpus policy](../18-PRIVATE-TEST-CORPUS.md).

## Verified technical baseline (recorded 2026-12-11–14)

The managed runtime uses fixed owner preview `http://192.168.1.12:5173`, backend 8080, isolated test frontend/backend 5174/8081. Owner confirmed live page and HMR from another LAN device. Build, fixed-port configuration, Compose, process ownership/lifecycle, backend integration and isolated E2E checks passed in the integrated baseline. At the application scaffold integration, all four services and backend health were reported healthy, with one upstream Starlette/httpx deprecation warning. The health timeout lacks a direct UI regression test. These are historical observed technical results, not a fresh runtime check in this documentation revision.

Synthetic actual Docker-context export excluded all protected endpoint config/secrets/corpus/results sentinels (6) and retained public control (1). Repeat for materially changed build contexts. The actual corpus and credentials were not inspected by this check.

Original commands and observed results: `make check-compose`, `make test-lifecycle` (16), `uv run --locked --directory backend pytest` (3), `npm run test:config` (3), `npm run build`, `make test-integration` (19), `make test-e2e` (2) passed at the environment baseline. `uv sync --locked` and `npm ci` reproduced dependencies; actual Python 3.12.16 and Node 24.23.0. Test resources isolated from persistent dev volumes, routine down preserves volumes, no fallback ports. See [operating baseline](../../decisions/BASELINE.md) for accepted constraints. Full runtime storage/retrieval, provider and agent acceptance remains pending. S02.1 identity acceptance is recorded separately below; full S02 acceptance is not claimed.

## Progress records

After each accepted task append a compact row with task ID, integrated SHA, actual tests/evidence, limitations and owner decisions. Record PASS/FAIL/BLOCKED/NOT RUN honestly. Update CURRENT only after applicable acceptance and local integration.

| Task | Integrated SHA | Acceptance and limitations |
|---|---|---|
| S01.1 | `d0c4d6a3156fe4362133e058c5fb606415bc1884` | Owner accepted ADR-0050 on 2026-12-14. `PYTHONOPTIMIZE=1 UV_CACHE_DIR=/tmp/ks-rag-s011-uv-cache make test-s011` PASS; `UV_CACHE_DIR=/tmp/ks-rag-s011-uv-cache make test-integration` PASS (21 tests); `make check-compose` PASS. The earlier targeted process-group shutdown failure remains unresolved and non-reproduced. Concurrent migration/lock contention, pool lifecycle, readiness and non-transactional recovery remain S01.2 acceptance obligations. S01.2 activation is in CURRENT.md only. |
| S01.2 | `fd708ca878b99abcf87190b602d5455506e6a8d9` | Owner accepted on 2026-12-14. Post-integration, `env -u PYTEST_ADDOPTS make test-integration` passed 63 tests and `make test-e2e` passed 3 tests. The managed development preview is ready at revision `s012_base`. [Verification, limits and future obligations](S01.2-POSTGRESQL-SUBSTRATE.md#external-review-follow-up). |
| S02.1 | `77df5fa185c7222c88db402dae0c02b35b739973` (reviewed implementation; integration also includes the acceptance record) | Owner accepted on 2026-12-14. Final managed integration 132 passed, E2E smoke 3 passed, focused policy/lifecycle 69 passed. Development `s021_clock` verified; identity disabled. Production release and restore reconciliation not accepted here. [Record](S02.1-IDENTITY-REVIEW-HANDOFF.md#owner-acceptance-and-integration). |
| S02.2 | `391fa7a37ca00b1cd0db815af378c93d275a086c` (reviewed implementation; integration also includes the closeout record) | Owner accepted on 2026-12-14. Workbench setup, sign-in/sign-out, current account and local preferences; 133 integration tests and Chromium E2E passed post-commit; rendered checks passed for the accepted preview. Existing Compose RAM gate tracked separately. [Record](S02.2-WORKBENCH.md#integration). |

The [pre-S02.3 follow-ups](PRE-S02.3-FOLLOW-UPS.md) updated the advisory capacity check and future identity requirements without reopening S02.2 or activating S02.3.
