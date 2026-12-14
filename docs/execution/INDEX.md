# Execution ledger

| Goal | Dependencies and base | State | Evidence | Integrated commit |
|---|---|---|---|---|
| G000 founding architecture review | Founding v0.6 at `edf5891` | Accepted (architecture review) | [Owner decision](../../decisions/ADR-0001-G000-OWNER-DECISION.md), [findings](G000-ARCHITECTURE-REVIEW.md), [decision packet](G000-DECISION-PACKET.md), [technical evidence](../../research/FOUNDING-TECHNICAL-EVIDENCE.md) | G000 closure commit on main |

## Phase 0 / Phase 1 goals

Use [ADR-0004](../../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md) for the retained technical foundation, [ADR-0006](../../decisions/ADR-0006-INCREMENTAL-PRODUCT-DELIVERY.md) for incremental capability delivery and [ADR-0007](../../decisions/ADR-0007-LIVE-APPLICATION-DELIVERY.md) for the live application reset. Active [dependency graph](PHASE-0-1-DEPENDENCIES.md) and [path to MS2](MS2-DELIVERY-PATH.md) govern sequencing.

| Goal | Type / outcome | Dependencies | State | Superpowers plan |
|---|---|---|---|---|
| [G001](goals/G001.md) | Research: R12 bounded environment decision | G000 | Complete (owner accepted) | [plan](../superpowers/plans/2026-12-11-g001-environment-decision.md) |
| [G002](goals/G002.md) | Implementation: minimal managed app, services and fixed-port owner preview | G001 | Accepted (`12b2b72`; owner-device page and HMR verified) | [plan](../superpowers/plans/2026-12-11-g002-managed-development-environment.md) |
| [G005](goals/G005.md) | Research: R01 ArcadeDB namespace capabilities | G001, G002 | Proposed | Candidate first: ArcadeDB 26.12.1 |
| [G006](goals/G006.md) | Research: R02 publication sealing/search isolation | G005, G002 | Proposed | No ready search until per-capability gate |
| [G007](goals/G007.md) | Research: R08 durable jobs/realtime comparison | G001, G002 | Proposed | PostgreSQL authority; accelerator evidence-gated |
| [G008](goals/G008.md) | Research: R09 uncertain-send capacity | G002 | Proposed | Independent of G007; fake provider; strict D36 criteria |
| [G009](goals/G009.md) | Early R14 and identity/egress decisions | G001, G002 | Proposed | Gates identity and real provider egress |
| [G010](goals/G010.md) | Research: narrow R03/R10 namespace path | G001, G002 | Proposed | No Data API freeze |
| [G011](goals/G011.md) | Bootstrap, identity, sessions and invite redemption | G002, G009, G023 | Proposed | First real setup, login, account/workbench; then complete invite/session acceptance |
| [G012](goals/G012.md) | Implementation: collection provisioning/deletion saga | G005, G010, G011, G017 | Proposed | Shared lifecycle/recovery owner is G017 |
| [G013](goals/G013.md) | Implementation: safe catalog and collection grants/access | G009, G011, G012, G017, G018 | Proposed | Uses shared authorized event delivery |
| [G014](goals/G014.md) | Persistent model registry, credentials and admin UI | G018, G023, G009 | Proposed | Configuration without provider calls |
| [G015](goals/G015.md) | Durable execution conformance and real Activity UI | G011, G012, G017, G022 | Proposed | Isolated technical fault harness; actual product job UI |
| [G016](goals/G016.md) | Shared Gateway and admitted durable provider effects | G001, G008, G009, G014, G023 | Proposed | G007/G017 conditional if required by research |
| [G017](goals/G017.md) | Shared Job Manager/event/SSE authority | G002, G007, G009, G011, G023 | Proposed | G022 consumes job fences |
| [G018](goals/G018.md) | User, invitation and team administration | G011 | Proposed | Collection grants remain G013 |
| [G019](goals/G019.md) | Research/decision: PostgreSQL access and migration tooling | G002; before persistent control-plane schema implementation | Proposed | Evaluate SQLAlchemy Core/ORM, Alembic and proportionate alternatives; no custom framework by default |
| [G020](goals/G020.md) | Research/decision: blob-storage backend behind stable interface | G002, G005, G006, G010 plus applicable ingestion-format/storage requirements | Proposed | Compare managed filesystem and proportionate service options; no implementation in G001/G002 |
| [G021](goals/G021.md) | Integrated real candidate verification | G016, G024, G018 | Proposed | [Milestone acceptance](FOUNDATION-ACCEPTANCE.md) |
| [G022](goals/G022.md) | Job-bound provider effects | G016, G017, G008 | Proposed | Extends G016 using G017 fences |
| [G023](goals/G023.md) | PostgreSQL control-plane substrate | G002, G019 | Proposed | Domain schemas owned by consumers |
| [G024](goals/G024.md) | Explicit model registry seed transition | G014, G001 | Proposed | Persistent registry is sole authority |
| [G025](goals/G025.md) | Persistent Tool Registry | G018, G023, G009 | Proposed | Later policy/runtime integration |

**Reset verification (2026-12-14):** reset implementation commit `6e7bc0c63562ccb944f017864decf69ede9e7fbd` restores the G002 application scaffold from `12b2b72` and retains a bounded, generic health check. `make dev-status` confirms the managed owner preview and all four services healthy at `http://192.168.1.12:5173`; browser inspection showed the health page and backend `OK`. Build, fixed-port configuration, Compose, lifecycle, isolated E2E and integration checks passed; the integration run reported one existing Starlette/httpx deprecation warning. The independent engineering check required correcting stale pending-reset wording; that is now corrected. It found no other reset blocker and noted that a direct UI test of the retained 10-second health timeout is not present. Rejected material was preserved outside the checkout at `/home/igor/projects/ks-rag-platform-reset-archive-20261214/rejected-ui-material.tar` (SHA-256 `e8e3a886f34f64557183557abf2b5c5bfdd4c04efc7125abebda7ed45812d3f1`).

**Next:** G019 is the next goal: PostgreSQL data-access and migration-tooling decision. G023 and G009 follow on their independent prerequisites, then G011 on the same live application. G019 remains proposed until its exact base SHA and reproducible research commands are recorded at activation. No feature gate is passed by this reset. Plan only the next ready goal.

**Retired IDs (do not activate or reuse as design inputs):** G003 (bounded research closure only; no final product UI acceptance), G004 (limited shell retired; no visual acceptance), G026 (stopped incomplete; no final design acceptance), G027 (never activated). Their goal specs, plans, mock/code and visual artifacts are removed from the active checkout. Historical ADR/technical references are traceability only. Git history is retained; no active goal, design directive or dependency remains.

## G000 closure evidence

- **C5 - PASS (synthetic Docker context).** Docker Engine 29.10.1 with the default BuildKit Docker driver built a scratch Dockerfile with `COPY . /context/` and exported with `docker build --progress=plain --output type=local,dest=<temporary-export> <synthetic-context>`. The context was a temporary directory populated with six protected-path sentinels and a public control. Using the founding rules from `edf5891` exported the two `config/*.local.env` sentinels and the public control (3/7). Using the updated repository-root rules exported only the public control (1/7). The fixture included the documented endpoint secret path, another local endpoint environment file, local endpoint JSON, root local env, a corpus file and a corpus-results file. The actual checkout was outside the build context. Future Dockerfiles or alternate contexts must preserve these exclusions.
- **Runtime validation remains open.** C1-C4 and M1-M12 feed [downstream research and implementation gates](G000-DECISION-PACKET.md#prioritized-dependency-order). This closure ran no service, endpoint, private-corpus or rendered UI acceptance tests. C5 verifies the current ignore rules with a real Docker build and synthetic data.
- **Routing evidence.** The configured technical, architecture and UX delegates completed the design review. The exact primary model and reasoning effort could not be verified from available session metadata. The owner accepted this limitation.

Historical G000/G001 handoff: G002 has since been accepted (see current ledger above). G019 gates persistent control-plane schema/migration implementation; G020 gates persistent blob-storage dependency before ingestion. Do not add application functionality or expose backend/stateful service ports as part of this documentation closure.

## Focused technology coverage review

[Component coverage and reuse review](../../research/2026-12-13-TECHNOLOGY-COVERAGE-REUSE.md) records stack coverage, reuse candidates and evidence limits. Use technical findings only; any former UI activation or design recommendation is superseded by ADR-0007. G019 gates persistent schemas; R04/R05/R06/R07/R13 are assigned to their real capability workstreams. No gate passed by this review.
