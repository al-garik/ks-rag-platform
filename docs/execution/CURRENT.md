# Current task — S00.1 — local engineering setup

State: BLOCKED pending owner review and acceptance of [ADR-0008](../../decisions/ADR-0008-DELIVERY-CONSOLIDATION.md). The repository consolidation itself is not runtime or setup verification.

After approval, use a fresh Codex primary session from the integrated main commit. Inspect actual local Git status, effective project/global configuration and available provider aliases; run the bounded checks in [model routing](../15-MODEL-ROUTING.md). Check that old rejected UI references are not active, there is one ordered plan, and the managed G002 preview remains intact. Do not change global provider/credentials or install unrelated tooling. Do not write product code.

Deliver: sanitized effective configuration and observed results, necessary narrow corrections (if any), actual commands, blockers, verified integrated commit and the S01.1 activation brief. No secrets, private corpus, new UI, research survey or simulated application. If a required model/tool is unavailable, state the blocker and seek owner decision; do not silently substitute. Stop for owner confirmation before activating S01.

Next after acceptance: S01.1 validates the leading PostgreSQL access/migration candidate against the actual installed environment, then S01.2 substrate and S01.3 owner-reviewed identity policy. Follow the numbered [roadmap](../12-ROADMAP.md); do not activate the entire stage or a standalone historical G019. Use [task template](GOAL-TEMPLATE.md) to record the exact next activation and evidence. No product implementation in S00.1.
