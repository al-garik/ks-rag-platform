# Phase 0 / Phase 1 dependency graph

Use this graph with the [goal specs](INDEX.md) and [ADR-0004](../../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md). The [2026-12-11 decision](PHASE-0-1-PLAN-DECISION.md) records the historical arrangement. Goal specifications own detailed acceptance.

```mermaid
flowchart TD
  G000 --> G001
  G001 --> G002
  G001 --> G003
  G002 --> G003
  G002 --> G004["G004 Production Mantine shell on live environment status"]
  G003 --> G004
  G004 --> G026["G026 Proposed product interaction and visual blueprint"]
  G026 --> G027["G027 Proposed production workbench foundation"]
  G027 --> G011
  G027 --> G013
  G027 --> G015
  G027 --> G018
  G001 --> G005
  G002 --> G005
  G005 --> G006
  G002 --> G006
  G001 --> G007
  G002 --> G007
  G002 --> G008
  G001 --> G009["G009 Early R14 and identity/egress decisions"]
  G002 --> G009
  G001 --> G010
  G002 --> G010
  G004 --> G011["G011 Bootstrap, identity, sessions and invite redemption"]
  G009 --> G011
  G023 --> G011
  G005 --> G012
  G010 --> G012
  G011 --> G012
  G017 --> G012
  G004 --> G013
  G009 --> G013
  G011 --> G013
  G012 --> G013
  G017 --> G013
  G018 --> G013
  G018 --> G014["G014 Persistent model registry, credentials and admin UI"]
  G023 --> G014
  G009 --> G014
  G004 --> G015["G015 Synthetic durable job vertical"]
  G011 --> G015
  G017 --> G015
  G022 --> G015
  G001 --> G016["G016 Shared Gateway and admitted durable provider effects"]
  G008 --> G016
  G009 --> G016
  G014 --> G016
  G023 --> G016
  G002 --> G017["G017 Shared Job Manager/event/SSE authority"]
  G007 --> G017
  G009 --> G017
  G011 --> G017
  G023 --> G017
  G004 --> G018["G018 User, invitation and team administration"]
  G011 --> G018
  G002 --> G019
  G002 --> G020
  G016 --> G021["G021 Integrated real candidate verification"]
  G024 --> G021
  G018 --> G021
  G016 --> G022["G022 Job-bound provider effects"]
  G017 --> G022
  G008 --> G022
  G002 --> G023["G023 PostgreSQL control-plane substrate"]
  G019 --> G023
  G014 --> G024["G024 Explicit model registry seed transition"]
  G001 --> G024
  G018 --> G025["G025 Persistent Tool Registry"]
  G023 --> G025
  G009 --> G025
  G021 --> FOUNDATION[Functional foundation exit]
  G005 --> G020
  G006 --> G020
  G010 --> G020
  G020 --> INGEST[Persistent ingestion blobs]
  G006 --> PUBLISH[Publication and affected search]
```

G020 also waits for applicable ingestion-format and storage requirements. G006 gates publication and affected search, while collection provisioning can proceed independently. G010 covers analytical namespace lifecycle only. The underlying G005–G010 research can proceed independently except where the graph indicates a dependency. A failed hypothesis can be valid research evidence and block the capability it tests.

Owner-accepted ADR-0006 adds G026/G027 after G004 and before broad dependent UI implementation. The [MS2 delivery path](MS2-DELIVERY-PATH.md) specifies outcomes and remaining gates beyond this graph. Independent substrate and research remain independent. The early integrated milestone runs G004/G026/G027 plus G019/G023 and G009, then G011/G018, G014/G024 and G016/G021 with G008 gating G016. G016 owns the sole provider path and applies first to durable non-job candidate operations. G007/G017 are mandatory for G022. If R09/R14 evidence requires a shared durable job primitive even for non-job probes, make the relevant G007/G017 increment a prerequisite of G016 before activation. G017 remains sole Job Manager and authorized event/replay owner. G012/G013/G015 consume that authority. G025 owns the later Tool Registry. [Milestone acceptance](FOUNDATION-ACCEPTANCE.md)

## Common per-goal execution rules

- Each fresh goal uses the latest integrated commit, clean-status inspection, its goal file and relevant contracts. The delivery workflow's 30–90 minute target is a heuristic, not a hard cap.
- Resources are bounded to local services and documented fixed ports. Direct HTTP LAN preview on 5173/5174 is owner-approved; backend and stateful service ports remain internal by default. No additional application/service port, external runtime endpoint without authorization, global configuration change, unrelated process termination, destructive volume operation or corpus disclosure.
- Implementation commits receive independent review and required tests before integration. UI implementation goals require real owner-accessible browser evidence and independent ks_ux_architect review using the configured role; owner approval is separate. Security/storage/capacity critical gates use Sol as specified.
- Integration uses a reviewed coherent commit on main or one approved integration branch. Parallel research uses isolated worktrees and the single fixed test slot; no parallel Compose stacks or implicit port allocation. Verify staged paths and secret/corpus exclusions before committing.
