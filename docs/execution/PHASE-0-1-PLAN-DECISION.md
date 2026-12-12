# Phase 0 / Phase 1 planning decision

Status: accepted. Owner review: 2026-12-11. Authority: owner-approved G001-G015 decomposition and targeted corrections in the current planning session. This records goal boundaries and implementation ownership only; it does not select unapproved technology or relax later acceptance gates.

> Historical decision. [ADR-0004](../../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md) revises foundation scope, sequencing and role reuse. The [current dependency graph](PHASE-0-1-DEPENDENCIES.md) governs execution. G021 now owns the candidate verification workflow, and G022 adds job fencing to the G016 Gateway.

## Accepted planning decisions

- G001 is the next execution objective. It decides only the runtime/transport/bootstrap and service pins needed for G002 and initial experiments; technology contracts remain with their research goals.
- G002 provides one minimal managed application, fixed-port services, hot reload and owner preview. G003 evaluates UI components/workflows inside that application. G004 creates the reusable production Design System and shell; owner inspects its actual running preview and approves visual direction before broad UI work. Terra review is independent and does not replace owner approval.
- R08/G007 and R09/G008 are research goals. Reproducible negative evidence is accepted research output and may block only its dependent capability. G008's fault experiment is independent of G007; G016's job-bound effect path later consumes G017's execution-fence contract, which depends on G007.
- G008 R09 capacity evidence depends on G002's PostgreSQL/fake-provider resources, not G007's queue/event choice; the shared Job Manager consumes G007 independently.
- G016 is the sole production owner of Model Gateway, provider effects and capacity reservations. G014 uses it for candidate health; G015 uses it for model-backed synthetic execution. Neither consumer duplicates its mechanisms. For job-bound effects, G016 validates the current G017 execution fence and returns durable receipts; G016 depends on G017 for that contract.
- G017 is the sole owner of durable job state/recovery, fence issuance and authorized event/outbox/SSE delivery. G012 binds lifecycle intent to its enqueue transaction; G013 binds grants to event append; G015 extends job commands/checkpoint behavior through G017. Consumers do not create competing persistence, recovery, notification or transport paths.
- G012/G013 must prove crash-safe transaction binding between their domain mutation and G017 enqueue/event append. R09's independent capacity research (G008) includes live cap reduction; admission pauses new calls until in-flight occupancy is below the reduced cap.
- G018 supplies real admin UI for invitations, users, account activation/disabling, platform-role assignment, teams and membership. G013 supplies collection-specific user/team grants and collection roles. No enterprise IAM expansion is included.
- G015's first job is synthetic and must demonstrate durable state/progress, shared-capacity wait, safe pause, checkpoint resume, cancellation/retry without duplicate effects, worker/browser recovery, stale/concurrent command handling, honest ETA/unknown, terminal history and authorized event replay.
- Each research hypothesis is distinct from experiment completion. Preserve and commit reviewed negative outcomes and appropriate harnesses. Do not integrate failed production behavior or accept unavailable capabilities as passed.
- Existing global engineering agents remain authoritative. Current installed role mappings were checked: technical_researcher/senior_engineer use Max; implementation_worker uses Flash; ux_architect uses Terra; principal_reviewer uses Sol; qa_engineer/code_reviewer use Luna. Use principal_reviewer for Sol critical gates; do not infer role/model mappings from names or modify global definitions.

## Deferred approval gates

- No technology-specific decision is pre-approved by this plan. Each owning research result and ADR returns with evidence where required.
- Owner approval of the running G004 visual direction remains required before broad screen implementation.
- Real product endpoints, external egress, additional ports and material capability reductions retain their existing owner-authorization gates.
- This plan does not authorize G001 experiments or application implementation in the planning session that recorded it.
