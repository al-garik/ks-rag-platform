# Execution ledger

| Goal | Dependencies and base | State | Evidence | Integrated commit |
|---|---|---|---|---|
| G000 founding architecture review | Founding v0.6 at `edf5891` | Accepted (architecture review) | [Owner decision](../../decisions/ADR-0001-G000-OWNER-DECISION.md), [findings](G000-ARCHITECTURE-REVIEW.md), [decision packet](G000-DECISION-PACKET.md), [technical evidence](../../research/FOUNDING-TECHNICAL-EVIDENCE.md) | G000 closure commit on main |

## G000 closure evidence

- **C5 - PASS (synthetic Docker context).** Docker Engine 29.10.1 with the default BuildKit Docker driver built a scratch Dockerfile with `COPY . /context/` and exported with `docker build --progress=plain --output type=local,dest=<temporary-export> <synthetic-context>`. The context was a temporary directory populated with six protected-path sentinels and a public control. Using the founding rules from `edf5891` exported the two `config/*.local.env` sentinels and the public control (3/7). Using the updated repository-root rules exported only the public control (1/7). The fixture included the documented endpoint secret path, another local endpoint environment file, local endpoint JSON, root local env, a corpus file and a corpus-results file. The actual checkout was outside the build context. Future Dockerfiles or alternate contexts must preserve these exclusions.
- **Runtime validation remains open.** C1-C4 and M1-M12 feed [downstream research and implementation gates](G000-DECISION-PACKET.md#prioritized-dependency-order). This closure ran no service, endpoint, private-corpus or rendered UI acceptance tests. C5 verifies the current ignore rules with a real Docker build and synthetic data.
- **Routing evidence.** The configured technical, architecture and UX delegates completed the design review. The exact primary model and reasoning effort could not be verified from available session metadata. The owner accepted this limitation.

Next action is a fresh Codex planning session to establish the dependency graph and bounded initial goals. Begin with G001 environment and transport, the narrow Phase 0 prerequisites and the initial Design System review. No application implementation began in G000.
