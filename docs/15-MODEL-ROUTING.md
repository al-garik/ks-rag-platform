# Engineering agents and local setup

## Harness-neutral lead, unchanged Codex routing

Either Codex or Freehand may host the one accountable primary lead. The same task cycle and acceptance gates apply in both; record actual work and evidence across a switch, and never run concurrent writers. Codex remains the configured model/delegate route below, including its project files under `.codex/`; harness interchange does not rename, replace or imply that Freehand can invoke those aliases. Use the existing Codex delegate setup when focused independent delegation is required. A Freehand session is not an independent reviewer of its own work, and mandatory independent reviews remain mandatory regardless of harness.

Freehand 0.1.5 in the current environment has no sandbox or command-approval gate. It runs local commands with the user's permissions. Review commands and targets before execution, preserve global config/credentials, and do not infer safety from absent prompts. The installed CLI offers no project settings/configuration convention needed here; root `AGENTS.md` remains the shared project instruction source. No Freehand-specific config file or global setting is introduced. Codex settings and model routing remain unchanged.

Freehand does not inherit D32's limited Codex/configured-subagent permission to inspect selected private-corpus content. Access to `test-corpus/` and derived data remains prohibited from Freehand unless the owner explicitly authorizes it for that task; see [corpus policy](18-PRIVATE-TEST-CORPUS.md).

## Freehand profile

Use this profile when Freehand hosts the primary task. Routine implementation and task ownership stay with the Lead; focused research and test execution may use the listed roles. Mandatory independent reviews must each run in a fresh Freehand session, separate from the Lead and from one another. A model change or second role in the Lead session is not an independent review. The Codex routing below is unchanged.

| Role | Freehand model | Use |
|---|---|---|
| Lead Engineer | `gpt-6.2-sol` | Accountable primary; routine task work, design, implementation, integration and evidence. |
| Technical Researcher / Quality Engineer | `gpt-6-luna` | Bounded routine research; mandatory independent Quality review in a fresh session. |
| Test Runner | `gpt-5.6-luna` | Prescribed test execution and observations; cannot accept its own work. |
| UX Reviewer | `gpt-6.2-sol` | Fresh rendered UX review for user-facing work. |
| Principal Reviewer | `gpt-6.3-astra` | Mandatory critical-gate review in a fresh session, separate from Lead and Quality review. For assigned UI work also apply the focused product-design challenge below. |

The Lead reconciles all session evidence and resolves findings. For Freehand UI review briefs, include the [UI acceptance contract and focused Principal product-design challenge](execution/UI-ACCEPTANCE.md#focused-principal-uiproduct-design-challenge). The UX Reviewer operates the actual journeys and applicable W01–W09 checks; the Principal, when assigned UI scope, additionally challenges the composition, hierarchy, data representation, discoverability, coherence and user task sequence on the rendered result. Preserve separate verdicts, existing independent-review and owner gates, and bounded review scope. Do not turn every minor UI change into a new Principal assignment.

One primary Lead Engineer owns the entire current increment: product understanding, architecture, coding, integration and evidence. Proposed starting primary: `gpt-6.2-sol` medium; high only for genuinely complex work after explicit selection. This is a trial configuration, not evidence that a specific model fixes prior failures. Measure actual quality, latency, tokens and rework. Product agents are unrelated.

| Delegate | Alias / effort | Use |
|---|---|---|
| `ks_technical_researcher` | `qwen4-max` / medium | One bounded technical uncertainty, sources and reproducible proof |
| `ks_test_runner` | `qwen3.8-flash` / medium | Prescribed independent test execution and observations |
| `ks_quality_engineer` | `gpt-6-luna` / high | Fresh independent engineering and behavioral review before integration |
| `ks_ux_architect` | `gpt-6.2-sol` / medium | Fresh rendered UX review for user-facing work; focused early critique when justified |
| `ks_principal_reviewer` | `gpt-6.2-sol` / high | Designated correctness-critical gates (auth, credentials, publication, isolation, effects/fencing, etc.) |

No standing architecture committee or separate implementation delegation by default. The lead covers product, system, knowledge, extension and UX design responsibilities. Read-only focused specialist consultation may be used if necessary; no recursive delegation. Brief with original task, relevant product/contract paths, actual code/evidence, exact question and expected output. Do not silently override aliases/efforts. An unavailable mandatory review remains BLOCKED. Global configuration and roles are preserved; global delegates require a concrete reason and explicit project context. 

After collecting a delegate's result, close its completed agent handle before allocating a new thread. Completed handles count toward the session limit until closed.

## S00: verify effective setup before coding

Use installed CLI/provider documentation and actual local configuration; do not assume advertised aliases, settings or support imply effective behavior. Keep the existing ksai-sub/LiteLLM provider, global instructions, approvals, credentials and project trust settings. Report sanitized observations only.

- Confirm installed Codex version and config precedence (global/project/CLI), actual model routing and reasoning effort using provider metadata/usage where available. Do not claim evidence unavailable to the local observer. Verify proposed lead and five role aliases resolve and can complete representative bounded requests; no broad benchmark.
- Verify Responses API tool call/result continuation and a native delegate result through the actual proxy. Check context limits/compaction behavior and meaningful accounting if observable. Distinguish provider failure, model limitation and task failure.
- Exercise actual Exa/Context7/Playwright capabilities used by the project: one focused docs query each and a read-only browser inspection of the managed preview. Confirm browser tools can inspect rendered state and screenshots, not only source code. No new mock app or test server.
- Inspect effective global AGENTS/skills and Superpowers workflows. Keep useful implementation/testing/review practices; resolve conflicting or duplicate planning loops by the smallest authorized project-level correction. Do not overwrite global files, secrets or provider settings. Record any remaining conflict requiring owner action.
- Confirm managed preview and isolated test setup remain intact. Record actual commands, results, evidence, costs where observable, corrections, limitations and next S01 task. Stop for owner confirmation before product implementation.

No local runtime verification is asserted by the repository consolidation itself. If a necessary tool or model fails, diagnose the actual failure or request an explicit decision; do not silently substitute or lower a mandatory gate. After S00, measure effectiveness on real tasks and change routing only with evidence.
