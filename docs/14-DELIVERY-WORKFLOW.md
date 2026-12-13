# Codex delivery workflow

This is the project-specific execution contract, not a new task-management framework. Existing global LiteLLM, MCP, Superpowers and project-lifecycle configuration stays in place. Model aliases must be checked against the installed provider; never overwrite working global configuration.

## Planning and continuity
Phase = milestone; Task = user-visible increment or research decision; Goal = bounded verifiable outcome in one fresh primary session; subagent = scoped delegation within that session. A subagent is not a substitute for a fresh primary session. Superpowers creates detailed implementation plans after design approval; avoid a competing plan format. Maintain `docs/execution/INDEX.md` as the short ledger, one goal file per accepted goal and one result record per attempt. Link relevant foundation, decisions, Superpowers plan, acceptance IDs, dependency goal IDs and exact base commit. New session reads AGENTS, FOUNDATION, decisions, ledger, selected goal and relevant docs/code, not every historical transcript. Planning session reads the full baseline once. Keep goal status planned/ready/running/blocked/review/accepted; status accepted requires evidence and reviewed integrated commit, not CLI goal completion alone. Record blockers, no speculative downstream work.

## Goal contract
Each goal has ID, scope and non-scope, dependencies, expected artifact, acceptance evidence, tests/commands, security and UI gates where relevant, model recommendation, base commit, budget/stop conditions, review assignment, integration procedure. Aim for one coherent outcome, typically a few focused changes rather than a whole phase. A 30–90 minute work target is a heuristic, not a guarantee or automatic budget. Split if unrelated changes, repeated compaction or unclear acceptance; do not break an atomic invariant merely to fit a time target. No fixed mandatory token count. Preserve existing behavior; add failure tests. Research goals produce reproducible probes, result and ADR, not production integration by default.

## Product alignment and vertical delivery

The coordinator briefs substantial work using the product objective, actual domain and service contracts, applicable decisions, core/plugin boundaries, failure risks, scope and observable evidence. Confirm this understanding concisely before edits. Routine work can inherit conclusions and targeted references from the brief. Provide critical instruction paths explicitly to delegates.

Review product alignment before consequential user-facing work and independently evaluate the rendered workflow after implementation. Browser and API verification use actual workflows. Technical research can be verified without a UI. Request architecture review when ownership or contracts materially change and focused critical review for identity, authorization, credentials, publication or admission. A bounded goal need only activate relevant specialists.

## Operating cycle
1. The baseline review and risk direction are accepted in [G000](execution/INDEX.md). Use a fresh Luna planning session for the dependency graph and bounded initial goals. Prepare implementation details as prerequisites are resolved.
2. Fresh session per goal: inspect Git status/base, read the goal and applicable docs, use relevant Superpowers skill and implement/test the bounded goal. Use default project roles and exact aliases in [model routing](15-MODEL-ROUTING.md). Use focused product and architecture review and the ADR-0005 corpus substitution check for consequential shared design.
3. Request independent review against original objectives and actual behavior using a fresh context. Use `ks_quality_engineer`, `ks_ux_architect` for rendered UX, and `ks_principal_reviewer` for the specified critical gates. The `ks_test_runner` preserves tests and reports observations. Reviewers assess adequacy independently. Resolve material findings and recheck fixes. Preserve owner decisions.
4. Record exact commands, results, unresolved limitations, decision changes and handoff. Commit coherent changes. For sequential work use main checkout or a single integration branch with clean commits. For parallel changes use isolated worktrees and fixed test resources/Compose project names per [17-DEV-ENVIRONMENT.md](17-DEV-ENVIRONMENT.md); serialize if occupied. Integrate reviewed branch into main with a deliberate merge (fast-forward when possible), rerun required tests on integrated state and update ledger. Push if remote configured and authorized. Delete worktree only after verifying integration and no uncommitted changes. A worktree shares Git objects, not checked-out files.
5. Start next fresh primary session from integrated commit. Never resume old session just for continuity; resume only interrupted same goal. Do not equate automatic compaction with fresh context.

## Initial goal set
Use the [execution ledger](execution/INDEX.md), [dependency graph](execution/PHASE-0-1-DEPENDENCIES.md) and [ADR-0004](../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md) for active scope and sequencing. G000 is accepted and G003 is closed. Keep existing research and acceptance IDs. Planning and technology choices advance as their prerequisites resolve.

## Agent configuration and environment
Use the project team in [model routing](15-MODEL-ROUTING.md). Preserve inherited provider configuration and global policy. Follow docs 16 and 17 for credential handling, fixed ports, hot reload and one owner-visible preview. Inspect ownership before changing listeners.
