# Codex engineering model routing

Codex engineering providers and product model providers are separate. The trusted project config retains the existing inherited provider, Luna medium default, Playwright and three project threads. Use explicit activation routing. Keep global settings and credentials outside project changes.

| Assignment | Configured role and alias |
|---|---|
| Coordination, integration, planning | Primary `gpt-6-luna`, medium |
| Product alignment, workflow semantics | `ks_product_architect`, `gpt-6.1-terra`, medium |
| Independent rendered UX and workflow design | `ks_ux_architect`, `gpt-6.1-terra`, medium |
| Ordinary architecture within accepted contracts | `ks_system_architect`, `gpt-6.1-terra`, medium |
| Substantial knowledge and plugin engineering | `ks_knowledge_engineer`, `ks_plugin_engineer`, `qwen4-max`, medium |
| Frontend/backend engineering and technical research | Global `senior_engineer`, `technical_researcher`, `qwen4-max`, medium |
| Bounded coding, CRUD forms, fixtures and tests | Global `implementation_worker`, `qwen3.8-flash`, medium |
| Routine execution of prescribed tests and hypotheses | `ks_test_runner`, `qwen3.8-flash`, medium |
| Independent technical QA and engineering review | Global `qa_engineer`, `code_reviewer`, `gpt-6-luna`, medium |
| Exceptional architecture or critical independent review | Global `principal_architect`, `gpt-6.2-sol`, medium, or `principal_reviewer`, `gpt-6.2-sol`, high |
| Lightweight extraction or image description | `qwen-3.6-35b` only after discovery confirms alias and availability |

The six native project roles carry recurring domain preparation and protect scarce Sol capacity. Reuse global Max for substantial frontend/backend work, with Terra for UX, and global Luna/Sol for independent QA/principal review. Critical findings still require the appropriate principal gate. Keep routine assignments focused and avoid activating roles whose expertise the goal does not need.

Use the Flash test runner for fixed test commands, prescribed hypotheses, exit-status capture and sanitized evidence. Luna QA owns independent adequacy and acceptance. The runner flags inconclusive tests and preserves the prescribed assertions.

Every substantial delegate receives explicit project AGENTS, product context, goal and applicable contract paths. The following references complement task preparation.

| Reused role | Add to the brief as applicable |
|---|---|
| Frontend engineer | Docs 09/13, current API and states, shell conventions, accessibility and browser evidence |
| Backend engineer | Docs 03/07/08 and applicable registry, authorization, schema/migration and failure contracts |
| QA and code reviewer | Owner objective, goal, applicable requirements and negative cases, independent inputs and expected observations |
| Principal reviewer | Original accepted invariant, actual implementation or boundary decision, reproducible fault evidence, threat/failure limits |

Each assignment names its scope, owner, deliverable and evidence. Review roles give findings and verdict, with no authority to waive owner decisions. UX design and acceptance use independent assignments. If a specialist is unavailable, record the actual status and use a suitably scoped fallback only where it preserves requirements. In a session opened before role changes, start fresh or verify actual role discovery first. See the [preparation evidence](execution/reviews/FOUNDATION-PREPARATION.md) for what the runtime established.

Native configuration references: [custom agents](https://developers.openai.com/codex/subagents#custom-agents) and [AGENTS.md discovery](https://developers.openai.com/codex/guides/agents-md). Project role instructions supplement the trusted project and global instruction layers. Review-only instructions do not define a permission boundary.
