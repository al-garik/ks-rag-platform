# Pre-S02.3 follow-ups — measured dev/test capacity and account requirements

Owner requested these two bounded changes after accepting and integrating S02.2. Baseline: clean `main` / `upstream/main` at `df15aa70f53e443f8949c476fb8ebeda547bd7d7`. Lead: Freehand. No S02.2 work was reopened and S02.3 was not activated.

## Compose memory observation

**Question:** Can the current isolated test workflow coexist with the unchanged live preview on this VM, despite the arithmetic comparison of configured container ceilings with two-thirds of guest RAM? Look for substantial available RAM through both suites, no sustained swap-out/pressure, no OOM evidence and normal completion. Do not extrapolate to Valkey-enabled tests or heavier future workloads.

- Ran `make dev-status` to verify the existing preview, then serial `env -u PYTEST_ADDOPTS make test-integration` and `make test-e2e` while leaving it up. Dev had PostgreSQL, ArcadeDB, ClickHouse and optional Valkey; each isolated test project ran the existing PostgreSQL, ArcadeDB and ClickHouse combination. No service reconfiguration or alternate lifecycle.
- Sampled once per second plus sampling overhead from about eight seconds before launch through eight seconds after cleanup: **208 samples over 226.8 s, no sample errors**. Collected guest `/proc/meminfo` (`MemTotal`, `MemAvailable`, `SwapTotal`, `SwapFree`), `/proc/vmstat` (`pswpin`, `pswpout`, `oom_kill`), `/proc/pressure/memory`, and each running project's cgroup v2 `memory.current`, `memory.stat` (`inactive_file`), `memory.swap.current` and `memory.events`. Identified only the fixed Compose projects via Docker labels; queried Docker `oom` events over the measurement window, including containers subsequently removed. Local ignored raw evidence: `.runtime/pre-s023-ram-samples.jsonl`, `.runtime/pre-s023-ram-result.log`, and `.runtime/pre-s023-test-{integration,e2e}.log`.

| Phase | Samples | Lowest guest `MemAvailable` | Peak summed managed cgroup charge | Peak charge less inactive file cache | Peak used guest swap |
|---|---:|---:|---:|---:|---:|
| Preview alone, before tests | 8 | 10,300 MiB | 1,049 MiB | 434 MiB | 1,036 MiB |
| Integration with preview up | 138 | 8,885 MiB | 1,599 MiB | 951 MiB | 1,036 MiB |
| Chromium E2E with preview up | 54 | 8,430 MiB | 1,447 MiB | 870 MiB | 1,038 MiB |
| Preview alone, after cleanup | 8 | 9,667 MiB | 986 MiB | 426 MiB | 1,038 MiB |

Across the interval, Linux reported 14,648–15,177 MiB total RAM. Guest swap already held about 1 GiB before the run; counters recorded **1.29 MiB in / 3.25 MiB out** during the full window. The heaviest observed test phase still left **8.2 GiB** available. Memory PSI cumulative stall deltas were **155 ms `some` / 130 ms `full`**. Host `oom_kill` did not increase, Docker reported **zero** OOM events, and every sampled dev/test cgroup reported zero `oom`/`oom_kill` events. Cgroup sums cover the containers, not host-side app processes or Chromium; host metrics account for the overall workload. Sampled peaks are not theoretical maxima.

**Decision:** sufficient headroom for the observed workflow. `make check-compose` still validates individual CPU/memory limits, pinned images, health checks, profiles, ports, network/volume isolation and build-context exclusions. Only the summed-limit comparison is advisory: **10,240 MiB required + 512 MiB optional Valkey** if both projects include it. No change to Compose definitions, test provisioning, isolation or launcher. Re-measure with materially heavier workloads or on a different host; this is not a bound for production or future cross-store suites.

## Requirements and acceptance

- **S02.3:** authenticated self-service password change (verify current password, current authority, audit and session invalidation) alongside existing invitation redemption and recovery, not a substitute for them.
- **S03.1:** every account can edit its own PostgreSQL-backed Unicode display name, optional contact email and simple avatar (initials or built-in icon, selectable color). Username is immutable and used for login; contact email provides no authentication or recovery authority. Language/theme remain browser-local.
- Updated product behavior, UX/board ownership, roadmap, decision and A01/platform acceptance contracts. No product code, schema, API or UI changed. Existing bootstrap, invite/recovery and admin authorization obligations remain intact.

## Verification

- Measured integration: **PASS**, 133 tests, one pre-existing warning. Measured Chromium E2E: **PASS**, four workflow groups and test slot cleanup.
- `make check-compose`: **PASS**, existing configuration/context checks passed; summed ceilings emit **WARNING** on this VM.
- Independent Quality (`gpt-6-luna`, `20261214-230922-2caa9c`): **accepted** product/UX/roadmap/decision/acceptance consistency and preservation of existing gates; no material documentation or link issues.
- Focused Python check (loaded the checker with `runpy`; patched reported host RAM and changed the effective PostgreSQL limit in memory): **PASS**. Above/below the advisory threshold emits `WARNING`/`INFO` without changing the failure list; individual memory-limit drift still causes exit status 1. No Compose definition was written.
- Independent Quality checker review (`gpt-6-luna`, `20261214-231315-28f968`): **accepted**. The aggregate comparison alone became advisory; fatal configuration/context checks and the launcher are unchanged.
