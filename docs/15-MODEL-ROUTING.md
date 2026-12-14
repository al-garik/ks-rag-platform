# Engineering agents and local setup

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
