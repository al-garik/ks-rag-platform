# Execution ledger

**Scheduling authority:** [ordered roadmap](../12-ROADMAP.md). **Only current activation:** [CURRENT.md](CURRENT.md). Historical G IDs are traceability and technical acceptance references, not competing execution queues. ADR-0008 is a proposal until owner acceptance; no implementation is authorized merely by opening or reviewing this branch.

| Outcome | State and evidence |
|---|---|
| G000 founding architecture review | Accepted in scope; [owner decision](../../decisions/ADR-0001-G000-OWNER-DECISION.md), [findings](G000-ARCHITECTURE-REVIEW.md), [decision packet](G000-DECISION-PACKET.md), [technical evidence](../../research/FOUNDING-TECHNICAL-EVIDENCE.md) |
| G001 environment decision | Accepted; [spec](goals/G001.md), [plan](../superpowers/plans/2026-12-11-g001-environment-decision.md) |
| G002 managed environment | Accepted at `12b2b72`; owner-device preview/HMR verified; [spec](goals/G002.md), [plan](../superpowers/plans/2026-12-11-g002-managed-development-environment.md) |
| Live UI reset | Integrated `6e7bc0c63562ccb944f017864decf69ede9e7fbd`; documented at `44d420414ce562b59663a66c642f66aaed0b9899`. Not visual/product acceptance. |
| S00.1 consolidation and local setup | Proposed; awaiting owner approval and local setup checks |
| S01–S14 | Planned with numbered tasks through MS2; no new gates passed |

**Reset verification (2026-12-14):** reset implementation commit `6e7bc0c63562ccb944f017864decf69ede9e7fbd` restores the G002 application scaffold from `12b2b72` and retains a bounded, generic health check. `make dev-status` confirms the managed owner preview and all four services healthy at `http://192.168.1.12:5173`; browser inspection showed the health page and backend `OK`. Build, fixed-port configuration, Compose, lifecycle, isolated E2E and integration checks passed; the integration run reported one existing Starlette/httpx deprecation warning. The independent engineering check required correcting stale pending-reset wording; that is now corrected. It found no other reset blocker and noted that a direct UI test of the retained 10-second health timeout is not present. Rejected material was preserved outside the checkout at `/home/igor/projects/ks-rag-platform-reset-archive-20261214/rejected-ui-material.tar` (SHA-256 `e8e3a886f34f64557183557abf2b5c5bfdd4c04efc7125abebda7ed45812d3f1`).

**Retired IDs:** G003/G004/G026/G027. Never activate or use as design inputs. G005–G025 that were unstarted are retained only as scope/acceptance references mapped to S01–S11; the new roadmap owns order. Preserve Git history and previous evidence; no claim of completion for any unexecuted gate.

## G000 closure evidence

- **C5 - PASS (synthetic Docker context).** Docker Engine 29.10.1 with the default BuildKit Docker driver built a scratch Dockerfile with `COPY . /context/` and exported with `docker build --progress=plain --output type=local,dest=<temporary-export> <synthetic-context>`. The context was a temporary directory populated with six protected-path sentinels and a public control. Using the founding rules from `edf5891` exported the two `config/*.local.env` sentinels and the public control (3/7). Using the updated repository-root rules exported only the public control (1/7). The fixture included the documented endpoint secret path, another local endpoint environment file, local endpoint JSON, root local env, a corpus file and a corpus-results file. The actual checkout was outside the build context. Future Dockerfiles or alternate contexts must preserve these exclusions.
- **Runtime validation remains open.** C1-C4 and M1-M12 feed [downstream research and implementation gates](G000-DECISION-PACKET.md#prioritized-dependency-order). This closure ran no service, endpoint, private-corpus or rendered UI acceptance tests. C5 verifies the current ignore rules with a real Docker build and synthetic data.
- **Routing evidence.** The configured technical, architecture and UX delegates completed the design review. The exact primary model and reasoning effort could not be verified from available session metadata. The owner accepted this limitation.

## Progress records

After each accepted task append a compact row with stage/task, integrated SHA, actual tests/evidence link, limitations and owner decisions. Do not copy the roadmap or specifications into this ledger. Record PASS/FAIL/BLOCKED/NOT RUN honestly. Update CURRENT.md only to the next ordered task after integration and applicable acceptance.
