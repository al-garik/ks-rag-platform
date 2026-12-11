# ADR-0001 - Founding review acceptance and delivery direction

Status: accepted by the owner on 2026-12-11. Scope: G000 review and approved directions for Phase 0 and Phase 1. Related decisions: D14, D17, D21, D23, D25, D28, D33-D37.

The owner accepted [C1-C5 and M1-M12](../docs/execution/G000-ARCHITECTURE-REVIEW.md) and approved [P1-P5](../docs/execution/G000-DECISION-PACKET.md) with the clarifications below. The findings carry forward into engineering plans. The acceptance covers the founding architecture review. Implementation mechanisms still require validation at their owning gates.

## P1. Publication and search isolation

PostgreSQL owns published head selection. Require sealed, immutable published generations, verified completion of contributing writes, and explicit compatibility and dependency membership. Search isolation blocks release of each affected retrieval capability.

Probe a pinned ArcadeDB release and choose the simplest conforming native path on evidence. Per-artifact indexes, isolated search epochs, graph duplication and custom search infrastructure remain candidate mechanisms. Material reductions in capability, coverage, ranking quality or availability require documentation and explicit owner approval.

## P2. Policy, retention and restore

Current authorization and classification take precedence over execution snapshots. Use lineage-aware access checks, controlled deletion, bounded retention, minimal non-content-bearing tombstones and explicit reporting when reproducibility is lost.

Restore into quarantine with external dispatch and ordinary user access disabled. Reconcile security policy, deletion, credentials and runnable work before reopening. Explicit administrative revalidation is acceptable when an independently trusted security history is unavailable. Use a proportionate recovery architecture for the initial product.

Keep retention, workspace quotas, backup schedules and RPO/RTO targets configurable. Propose initial defaults based on measured workloads and recovery trials. Logical deletion and access revocation prevent further authorized retrieval and delivery. Define and test the treatment of in-flight operations, retained derivatives, historical outputs, backups and bytes already delivered.

## P3. Uncertain provider requests

Fail closed by default. Keep potentially occupied capacity reserved after a client timeout, worker lease expiry or cancellation request. Release it after confirmed termination or a verified, audited reset by an authorized operator. Count aliases and endpoint revisions against shared physical capacity. Any less restrictive recovery policy requires explicit owner approval, endpoint-specific configuration and documented residual risk.

## P4. Phase boundaries and preview

Fixed port assignments are development frontend **5173**, development backend **8080**, test frontend **5174**, and test backend **8081**. The dedicated development machine may be provisioned under existing permission and engineering policy. The owner approves direct HTTP access to frontend previews over the trusted home LAN for ordinary application development and testing, including authenticated and confidential workflows. No TLS, proxy, tunnel, VPN, private DNS, added firewall rule or IP allowlist is a development prerequisite. Preserve product authentication, authorization, confidentiality, secret handling and integrity; any HTTP-specific cookie/transport settings are explicit development-only configuration and cannot silently become production defaults. Keep backend/stateful ports internal by default; production HTTPS and deployment hardening are release requirements. G001 records the stack and scope; G002 verifies owner-device reachability and HMR. Maintain one stable preview with frontend hot reload and managed backend reload. Inspect port ownership, reuse healthy owned services and stop only confirmed stale owned processes safely. Port conflicts authorize neither fallback ports, unrelated process termination nor persistent-data removal.

Correct the endpoint-secret exclusion immediately and verify the effective build context with synthetic sentinels. Establish the initial Design System, shell and visual direction before wider screen implementation. Actual rendered browser evidence and independent UX assessment are mandatory. Owner visual approval is separate.

## P5. Coordination and orchestration

Use PostgreSQL-first dispatch as the investigation baseline. Valkey remains preferred where it demonstrates meaningful operational, architectural or performance benefits. Durable execution, responsiveness, real-time behavior, recovery, resource admission and pause/resume/cancel requirements apply to either choice. Prefer maintained established components for orchestration.

Start R15 with direct LangGraph. Reuse LangChain components where they provide verified value. Evaluate Deep Agents when the adaptive research harness is relevant. The first agent may be simple. Platform contracts must accommodate complex agent plugins, branching, multiple model roles, subagents, checkpoints, HITL, shared budgets and durable recovery. Platform-owned authorization, Model Gateway, Knowledge Access, Tool Registry, Job Manager and Working Space remain mandatory.

## Phase 1 and handoff

The first approved working vertical comprises the production Design System and shell, real authentication and sessions, collection provisioning and lifecycle, a safe catalog, and access requests, grants, denial and revocation across separate sessions. Establish technology choices and narrow prerequisites before dependent implementation. Follow with the persistent model registry and durable job flow in bounded, dependency-ordered increments.

Portable synthetic regressions and opt-in private-corpus evaluation remain separate. Use the private corpus at relevant engineering stages under [doc 18](../docs/18-PRIVATE-TEST-CORPUS.md). Keep originals, sensitive derivatives and secrets outside commits and build artifacts.

The [decision packet](../docs/execution/G000-DECISION-PACKET.md#prioritized-dependency-order) and [research gates](../docs/11-RESEARCH-ACCEPTANCE.md) own the unresolved runtime experiments. The exact primary model and reasoning effort for G000 could not be verified using session metadata. The owner accepted G000 with this limitation and did not require a repeat. The next fresh Codex session decomposes the approved scope into bounded goals and dependency order.
