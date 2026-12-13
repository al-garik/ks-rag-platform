# Execution ledger

| Goal | Dependencies and base | State | Evidence | Integrated commit |
|---|---|---|---|---|
| G000 founding architecture review | Founding v0.6 at `edf5891` | Accepted (architecture review) | [Owner decision](../../decisions/ADR-0001-G000-OWNER-DECISION.md), [findings](G000-ARCHITECTURE-REVIEW.md), [decision packet](G000-DECISION-PACKET.md), [technical evidence](../../research/FOUNDING-TECHNICAL-EVIDENCE.md) | G000 closure commit on main |

## Phase 0 / Phase 1 goals

The [original planning decision](PHASE-0-1-PLAN-DECISION.md) is historical where amended by [ADR-0004](../../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md). Use the current [dependency graph](PHASE-0-1-DEPENDENCIES.md) and individual goal specs. G003 closure integrated at `b3fe01b912ba1272fbf778532040e7c960c6f45e`. See [preparation and handoff](reviews/FOUNDATION-PREPARATION.md).

| Goal | Type / outcome | Dependencies | State | Superpowers plan |
|---|---|---|---|---|
| [G001](goals/G001.md) | Research: R12 bounded environment decision | G000 | Complete (owner accepted) | [plan](../superpowers/plans/2026-12-11-g001-environment-decision.md) |
| [G002](goals/G002.md) | Implementation: minimal managed app, services and fixed-port owner preview | G001 | Accepted (`12b2b72`; owner-device page and HMR verified) | [plan](../superpowers/plans/2026-12-11-g002-managed-development-environment.md) |
| [G003](goals/G003.md) | Research: R11 workflow/component evaluation in the managed app | G001, G002 | Closed early by owner; findings accepted, remaining experiments deferred | [closure and evidence](reviews/G003/CLOSURE.md) · [ADR-0003](../../decisions/ADR-0003-G003-UI-RESEARCH-CLOSURE.md) |
| [G004](goals/G004.md) | Production Mantine workbench foundation on live environment status | G002, G003 | Limited foundation approved; Task 3 accepted, local integration pending | [Activation and owner decision](reviews/G004/ACTIVATION.md) · [Executable plan](../superpowers/plans/2026-12-12-g004-production-ui-foundation.md) |
| [G005](goals/G005.md) | Research: R01 ArcadeDB namespace capabilities | G001, G002 | Proposed | Candidate first: ArcadeDB 26.12.1 |
| [G006](goals/G006.md) | Research: R02 publication sealing/search isolation | G005, G002 | Proposed | No ready search until per-capability gate |
| [G007](goals/G007.md) | Research: R08 durable jobs/realtime comparison | G001, G002 | Proposed | PostgreSQL authority; accelerator evidence-gated |
| [G008](goals/G008.md) | Research: R09 uncertain-send capacity | G002 | Proposed | Independent of G007; fake provider; strict D36 criteria |
| [G009](goals/G009.md) | Early R14 and identity/egress decisions | G001, G002 | Proposed | Gates identity and real provider egress |
| [G010](goals/G010.md) | Research: narrow R03/R10 namespace path | G001, G002 | Proposed | No Data API freeze |
| [G011](goals/G011.md) | Bootstrap, identity, sessions and invite redemption | G004, G009, G023 | Proposed | Actual setup, login and registration |
| [G012](goals/G012.md) | Implementation: collection provisioning/deletion saga | G005, G010, G011, G017 | Proposed | Shared lifecycle/recovery owner is G017 |
| [G013](goals/G013.md) | Implementation: safe catalog and collection grants/access | G004, G009, G011, G012, G017, G018 | Proposed | Uses shared authorized event delivery |
| [G014](goals/G014.md) | Persistent model registry, credentials and admin UI | G018, G023, G009 | Proposed | Configuration without provider calls |
| [G015](goals/G015.md) | Synthetic durable job vertical | G004, G011, G017, G022 | Proposed | Uses G017 and job-fenced Gateway |
| [G016](goals/G016.md) | Shared Gateway and admitted durable provider effects | G001, G008, G009, G014, G023 | Proposed | G007/G017 conditional if required by research |
| [G017](goals/G017.md) | Shared Job Manager/event/SSE authority | G002, G007, G009, G011, G023 | Proposed | G022 consumes job fences |
| [G018](goals/G018.md) | User, invitation and team administration | G004, G011 | Proposed | Collection grants remain G013 |
| [G019](goals/G019.md) | Research/decision: PostgreSQL access and migration tooling | G002; before persistent control-plane schema implementation | Proposed | Evaluate SQLAlchemy Core/ORM, Alembic and proportionate alternatives; no custom framework by default |
| [G020](goals/G020.md) | Research/decision: blob-storage backend behind stable interface | G002 plus ingestion-format/storage requirements; before ingestion depends on persistent blob storage | Proposed | Compare managed filesystem and proportionate service options; no implementation in G001/G002 |
| [G021](goals/G021.md) | Integrated real candidate verification | G016, G024, G018 | Proposed | [Milestone acceptance](FOUNDATION-ACCEPTANCE.md) |
| [G022](goals/G022.md) | Job-bound provider effects | G016, G017, G008 | Proposed | Extends G016 using G017 fences |
| [G023](goals/G023.md) | PostgreSQL control-plane substrate | G002, G019 | Proposed | Domain schemas owned by consumers |
| [G024](goals/G024.md) | Explicit model registry seed transition | G014, G001 | Proposed | Persistent registry is sole authority |
| [G025](goals/G025.md) | Persistent Tool Registry | G018, G023, G009 | Proposed | Later policy/runtime integration |

G004 is the next proposed implementation. Activate only in a fresh session and record the actual integrated base. Prepare later implementation plans as prerequisites resolve. G019 precedes persistent schemas and G020 precedes persistent ingestion blob use.

## G000 closure evidence

- **C5 - PASS (synthetic Docker context).** Docker Engine 29.10.1 with the default BuildKit Docker driver built a scratch Dockerfile with `COPY . /context/` and exported with `docker build --progress=plain --output type=local,dest=<temporary-export> <synthetic-context>`. The context was a temporary directory populated with six protected-path sentinels and a public control. Using the founding rules from `edf5891` exported the two `config/*.local.env` sentinels and the public control (3/7). Using the updated repository-root rules exported only the public control (1/7). The fixture included the documented endpoint secret path, another local endpoint environment file, local endpoint JSON, root local env, a corpus file and a corpus-results file. The actual checkout was outside the build context. Future Dockerfiles or alternate contexts must preserve these exclusions.
- **Runtime validation remains open.** C1-C4 and M1-M12 feed [downstream research and implementation gates](G000-DECISION-PACKET.md#prioritized-dependency-order). This closure ran no service, endpoint, private-corpus or rendered UI acceptance tests. C5 verifies the current ignore rules with a real Docker build and synthetic data.
- **Routing evidence.** The configured technical, architecture and UX delegates completed the design review. The exact primary model and reasoning effort could not be verified from available session metadata. The owner accepted this limitation.

G001 remains complete. Next: prepare and activate G002 in a fresh session from the integrated documentation closure commit; G002 must verify owner-device HTTP LAN reachability/HMR and establish the reproducible managed environment. G002 remains unstarted here. G019 gates persistent control-plane schema/migration implementation; G020 gates persistent blob-storage dependency before ingestion. Do not add application functionality or expose backend/stateful service ports as part of this documentation closure.

## Focused technology coverage review

[Component coverage and reuse review](../../research/2026-12-13-TECHNOLOGY-COVERAGE-REUSE.md) records current stack coverage, reuse candidates, evidence limits and decision timing. Its later clarifications correct interpretation and ownership wording; they are not completed experiments or new technical decisions. It identifies no new G004 prerequisite or blocker. G019 remains the already-planned gate before G023 and durable control-plane schemas; R04/R05/R06/R07/R13 still need bounded owning goals when their later phase is decomposed. This review does not activate G004 or expand its scope.
