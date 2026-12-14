# Codex engineering model routing

Use project-scoped roles by default. Global policy, provider configuration, skills and agents remain available. Record the reason and supply explicit project context when a justified global exception is needed. A mandatory principal gate remains BLOCKED if the designated review cannot run.

| Assignment | Native project role | Alias | Effort |
|---|---|---|---|
| Product and user objectives | `ks_product_architect` | `gpt-6.1-terra` | high |
| Architecture and failure contracts | `ks_system_architect` | `gpt-6.1-terra` | high |
| UX design and independent rendered review | `ks_ux_architect` | `gpt-6.2-sol` | medium |
| Knowledge semantics, access and evidence | `ks_knowledge_engineer` | `qwen4-max` | medium |
| Plugin contributions and runtime integration | `ks_plugin_engineer` | `qwen4-max` | medium |
| Substantial implementation and integration | `ks_senior_engineer` | `qwen4-max` | medium |
| Bounded implementation | `ks_programmer` | `qwen3.8-flash` | medium |
| Focused technical research | `ks_technical_researcher` | `qwen4-max` | medium |
| Prescribed tests and hypotheses | `ks_test_runner` | `qwen3.8-flash` | medium |
| Independent engineering and behavioral acceptance | `ks_quality_engineer` | `gpt-6-luna` | high |
| Exceptional correctness-critical independent review | `ks_principal_reviewer` | `gpt-6.2-sol` | high |

The primary coordinator uses explicit `gpt-6-luna` medium for normal goal execution and owns coordination, integration and delivery. Reserve Sol implementation for justified, authorized exceptions. Lightweight extraction can use `qwen-3.6-35b` after alias and capability discovery. Engineering provider setup is separate from product runtime configuration.

In active specs, Max implementation maps to Senior Engineer or the appropriate Knowledge or Plugin Engineer. Max research maps to Technical Researcher. Flash implementation maps to Programmer and prescribed execution to Test Runner. Independent Luna reviews map to Quality Engineer. Follow the collaborative architecture gate in AGENTS.md. Use Product, System and UX Architects on shared application design; use separate UX contexts for authoring and rendered acceptance. The configured UX role uses Sol medium; this is a role-specific assignment, not a general escalation of engineering models.

Brief delegates with the actual objective, AGENTS.md, product context, goal and applicable contract paths. Frontend engineering adds docs 09/13 and real API/state contracts. Backend engineering adds applicable docs 03/07/08, registry and migration contracts. Acceptance uses the original user/system objective and observable evidence. Use the smallest relevant team. Review instructions alone do not define a permission boundary.

Native role files live under `.codex/agents/` in this trusted project. Start a fresh context after role configuration changes. Historical role validation is retained outside the active design tree; verify actual aliases and invocation when needed. See [native configuration documentation](https://developers.openai.com/codex/subagents#custom-agents).
