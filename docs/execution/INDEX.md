# Execution ledger

| Goal | Dependencies and base | State | Evidence | Integrated commit |
|---|---|---|---|---|
| G000 founding architecture review | Founding v0.6 at `edf5891` | Accepted (architecture review) | [Owner decision](../../decisions/ADR-0001-G000-OWNER-DECISION.md), [findings](G000-ARCHITECTURE-REVIEW.md), [decision packet](G000-DECISION-PACKET.md), [technical evidence](../../research/FOUNDING-TECHNICAL-EVIDENCE.md) | G000 closure commit on main |

## Approved Phase 0 / Phase 1 goals

The owner-approved boundaries are recorded in [PHASE-0-1-PLAN-DECISION.md](PHASE-0-1-PLAN-DECISION.md); the [dependency graph](PHASE-0-1-DEPENDENCIES.md) owns the dependency and research-blocker details. G001 is complete. Its owner-approved stack and preview decisions are recorded in ADR-0002; G002 owns actual owner-device access/HMR acceptance. Planning base: G000 integrated at `816f4715f314f42c26a2331eda5d443a3c38583e`; G001 dependency baseline: `d0a0fadc4a31ad7bf2cf7cd00b455186cdee7f30`. Descendants record the G000 closure and baseline pin, then clarify endpoint secret loading; these are documentation changes, with the endpoint clarification relevant to G001 bootstrap research. The tree was clean at G001 start.

| Goal | Type / outcome | Dependencies | State | Superpowers plan |
|---|---|---|---|---|
| [G001](goals/G001.md) | Research: R12 bounded environment decision | G000 | Complete (owner accepted) | [plan](../superpowers/plans/2026-12-11-g001-environment-decision.md) |
| [G002](goals/G002.md) | Implementation: minimal managed app, services and fixed-port owner preview | G001 | Accepted (`12b2b72`; owner-device page and HMR verified) | [plan](../superpowers/plans/2026-12-11-g002-managed-development-environment.md) |
| [G003](goals/G003.md) | Research: R11 workflow/component evaluation in the managed app | G001, G002 | Closed early by owner; findings accepted, remaining experiments deferred | [closure and evidence](reviews/G003/CLOSURE.md) · [ADR-0003](../../decisions/ADR-0003-G003-UI-RESEARCH-CLOSURE.md) |
| [G004](goals/G004.md) | Implementation: reusable Design System and application shell | G002, G003; owner preview/visual approval | Proposed | Detailed plan after R11 result |
| [G005](goals/G005.md) | Research: R01 ArcadeDB namespace capabilities | G001, G002 | Proposed | Candidate first: ArcadeDB 26.12.1 |
| [G006](goals/G006.md) | Research: R02 publication sealing/search isolation | G005, G002 | Proposed | No ready search until per-capability gate |
| [G007](goals/G007.md) | Research: R08 durable jobs/realtime comparison | G001, G002 | Proposed | PostgreSQL authority; accelerator evidence-gated |
| [G008](goals/G008.md) | Research: R09 uncertain-send capacity | G002 | Proposed | Independent of G007; fake provider; strict D36 criteria |
| [G009](goals/G009.md) | Research: early R14 authorization/egress | G001, G002 | Proposed | Full restore remains later |
| [G010](goals/G010.md) | Research: narrow R03/R10 namespace path | G001, G002 | Proposed | No Data API freeze |
| [G011](goals/G011.md) | Implementation: identity/session foundation | G002, G004, G009, G019 | Proposed | Admin UI is G018 |
| [G012](goals/G012.md) | Implementation: collection provisioning/deletion saga | G005, G010, G011, G017 | Proposed | Shared lifecycle/recovery owner is G017 |
| [G013](goals/G013.md) | Implementation: safe catalog and collection grants/access | G004, G009, G011, G012, G017, G018 | Proposed | Uses shared authorized event delivery |
| [G014](goals/G014.md) | Implementation: persistent model/tool endpoint registry | G001, G011, G016, G018, G019 | Proposed | Gateway/admission owner is G016 |
| [G015](goals/G015.md) | Implementation: synthetic durable job vertical | G004, G008, G011, G016, G017 | Proposed | Extends G017; calls G016; queue/wakeup selected by G007 through G017 |
| [G016](goals/G016.md) | Implementation: sole Model Gateway/admission/effect owner | G001, G002, G008, G017, G019 | Proposed | Validates G017 job fences; critical Sol review via principal_reviewer |
| [G017](goals/G017.md) | Implementation: sole Job Manager/event/SSE owner | G002, G007, G009, G011, G019 | Proposed | Consumed by G012/G013/G015 |
| [G018](goals/G018.md) | Implementation: admin user/team/platform-role UI | G004, G011 | Proposed | Collection grants remain G013 |
| [G019](goals/G019.md) | Research/decision: PostgreSQL access and migration tooling | G002; before persistent control-plane schema implementation | Proposed | Evaluate SQLAlchemy Core/ORM, Alembic and proportionate alternatives; no custom framework by default |
| [G020](goals/G020.md) | Research/decision: blob-storage backend behind stable interface | G002 plus ingestion-format/storage requirements; before ingestion depends on persistent blob storage | Proposed | Compare managed filesystem and proportionate service options; no implementation in G001/G002 |
Detailed executable implementation plans are intentionally deferred until their preceding research decisions and, for UI, owner visual approval are available. G019 is a prerequisite before any persistent control-plane schema/migration implementation; G020 is a prerequisite before ingestion depends on persistent blob storage. Each goal runs in a fresh primary session on an integrated commit; parallel research may use isolated worktrees and the agreed test slot only.

## G000 closure evidence

- **C5 - PASS (synthetic Docker context).** Docker Engine 29.10.1 with the default BuildKit Docker driver built a scratch Dockerfile with `COPY . /context/` and exported with `docker build --progress=plain --output type=local,dest=<temporary-export> <synthetic-context>`. The context was a temporary directory populated with six protected-path sentinels and a public control. Using the founding rules from `edf5891` exported the two `config/*.local.env` sentinels and the public control (3/7). Using the updated repository-root rules exported only the public control (1/7). The fixture included the documented endpoint secret path, another local endpoint environment file, local endpoint JSON, root local env, a corpus file and a corpus-results file. The actual checkout was outside the build context. Future Dockerfiles or alternate contexts must preserve these exclusions.
- **Runtime validation remains open.** C1-C4 and M1-M12 feed [downstream research and implementation gates](G000-DECISION-PACKET.md#prioritized-dependency-order). This closure ran no service, endpoint, private-corpus or rendered UI acceptance tests. C5 verifies the current ignore rules with a real Docker build and synthetic data.
- **Routing evidence.** The configured technical, architecture and UX delegates completed the design review. The exact primary model and reasoning effort could not be verified from available session metadata. The owner accepted this limitation.

G001 remains complete. Next: prepare and activate G002 in a fresh session from the integrated documentation closure commit; G002 must verify owner-device HTTP LAN reachability/HMR and establish the reproducible managed environment. G002 remains unstarted here. G019 gates persistent control-plane schema/migration implementation; G020 gates persistent blob-storage dependency before ingestion. Do not add application functionality or expose backend/stateful service ports as part of this documentation closure.
