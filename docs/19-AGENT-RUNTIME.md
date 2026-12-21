# Agent runtime and orchestration

Status: provisional design and mandatory research gate. This concerns product agents, not Codex engineering agents (doc 15). Prefer a proven self-hostable library over implementing an agent loop or graph executor from scratch. LangGraph OSS is the leading candidate; selective LangChain components and the self-hosted Deep Agents SDK are candidates for higher-level harnesses. The accepted backend is Python; evaluate alternatives such as Pydantic AI only if a material required property fails. Do not implement multiple engines merely to demonstrate abstraction. No mandatory LangSmith service, external tracing, hosted agent server, or additional workflow infrastructure. Verify exact releases, licenses, dependency footprint and API behavior. The final choice requires focused evidence and staged R15 acceptance.

## Ownership and integration

The [current decisions](DECISIONS.md) retain platform-owned authorization, Model Gateway, Knowledge Access, Tool Registry, Job Manager and Working Space. Start R15 with direct LangGraph. Reuse LangChain components where verified and evaluate Deep Agents when the adaptive harness is relevant. Design contracts to support complex plugin workflows, multiple model roles, branching, subagents, checkpoints, HITL, shared budgets and durable recovery even when the first agents use a small subset.

- Platform owns user/session authorization, explicit collection scope, model/tool registry and gateway, capacity reservations, execution budgets, durable job ledger, HITL, workspace, evidence, audit, retention and SSE. Engine owns internal workflow state, transitions, branching, loops, task dependencies and orchestration. Existing ingestion jobs need not use the agent engine.
- Provide a narrow internal runtime adapter for start, resume, inspect checkpoint, cooperative pause/cancel and typed events. Do not create a universal graph DSL or lowest-common-denominator multi-engine framework. Plugin authors may use the selected engine's native APIs within the approved SDK boundary.
- All model calls (planner, worker, critic, summarizer, structured-output retry, subagent, query rewriting) use the platform gateway, acquire applicable configured endpoint/model/shared-pool capacity with no implicit global cap, and consume shared run budgets. No provider SDK instantiated directly with arbitrary credentials; agent engine wrappers invoke the already verified Gateway, including when reusing LangChain model abstractions; validate adapter support for tool calling, streaming, structured output and cancellation against configured local/cloud endpoints. Engine retries must not multiply gateway retries. No slot is held while waiting for HITL or a child run; release only on confirmed completion or the documented uncertain-request policy.
- Tools, files, memory, knowledge retrieval, calculations and external search use platform capability adapters. Disable or replace default filesystem, shell, web, unrestricted memory, remote telemetry and automatic skill-loading features that bypass policy. Do not execute uploaded scripts. No generated-code execution in v1. Trusted plugin code is not an enforced hostile-code sandbox; deployment egress and installation review remain necessary.
- Every tool invocation and replay reauthorizes against current grants and frozen selected scope; child agents may receive subsets, never supersets. Treat tool results and source text as untrusted. A checkpoint, trace or cached response is not a permission grant. Protect state/history/results under the strictest source sensitivity and lineage rules in doc 08.

## Agent plugin contract
A package declares stable agent ID/version, SDK and runtime compatibility, purpose, user-visible description, input/output contracts, workflow entry point, applicable model/tool capabilities and config/UI contributions, default budgets, checkpoint schema/version and migration policy. Admin publishes approved code and configurations; user chooses collections and permitted settings per session. A workflow is code, not necessarily a user-editable graph. No visual agent builder in baseline.

Example configuration (illustrative, not final schema):
```yaml
agent: evidence-investigator
version: 1.0.0
workflow: investigate
model_roles:
  planner: {profile_ref: research-planner}
  investigator: {profile_ref: research-worker}
  composer: {profile_ref: research-writer}
tools: [knowledge.describe, knowledge.read, knowledge.search, data.query, evidence.resolve, workspace.write]
limits:
  max_model_calls: 40
  max_tool_calls: 100
  max_parallel_branches: 2
  max_steps: 120
  wall_seconds: 1800
  max_workspace_bytes: 10485760
ui:
  input_schema: investigation-input-v1
  result_view: investigation-result-v1
```
Model roles resolve to registry profiles; no hardcoded provider secrets or model names. Validate compatibility, permitted overrides and required capabilities at launch. Persist immutable plugin version, configuration, resolved model identities and scope for a run; a model change is explicit and audited, not silent fallback across trust classes. Config can be hierarchical (agent defaults, admin profile, allowed user overrides); validate effective values and bounds. Nested agents share parent resource ceilings. Limit total fan-out, depth, time, tokens, tool calls and outputs globally; avoid parallel branches deadlocking on scarce endpoints.

## Durable execution and state
Separate AgentSession (user interaction state and authorized scope) from AgentRun (one execution), engine thread/checkpoint reference, platform Job/attempt and stable Step/Invocation IDs. A session can contain several runs; serialize conflicting resumes on one engine thread with leases/fencing. Engine checkpoints belong to a protected PostgreSQL namespace or equivalent approved durable store; they are not the authoritative platform job status. Use stable run/checkpoint correlation and reconcile interrupted commits between engine and job ledger. No raw engine state sent to browser. Store references to large tool outputs/evidence/artifacts rather than duplicating corpora in checkpoints. Retention and deletion cover engine state, history, traces and files. Secrets never serialized. Version pin resumable workflows; incompatible upgrades drain old runs or explicitly migrate/restart with visible limitations.

LangGraph checkpoints can persist thread state and interrupts can resume a workflow; resumption may re-execute a node from its beginning. Checkpointing alone does not guarantee exactly-once side effects. Stable invocation IDs and durable effect receipts, idempotent writes and retry reconciliation are required. If a remote model response is lost, do not claim exactly-once billing/execution; use gateway uncertainty policy. No automatic replay of ambiguous external side effects. Persist output before emitting completed events. On crash after checkpoint but before job event, reconcile from durable state without duplicating effects; test reverse order too.

Pause is cooperative at safe boundaries; cancellation prevents new work and drains in-flight calls according to doc 07. Human interrupt maps to a persisted platform HITL task, not a blocking worker thread. Resume validates response schema, current grants, task version and duplicate submissions. Job events provide reconnectable sequence numbers and durable user-visible summaries; token deltas may be transient but finalized messages are persisted. Do not expose private model reasoning; emit observable actions, tool calls, results and concise progress. No invented percent/ETA for unbounded adaptive research.

## First two agents and evolution
1. Knowledge assistant: bounded model/tool loop with explicit collection descriptions, verified available knowledge operations (initially search/read/lookup, supported structure/relationship traversal, limited exact typed operations and evidence), final cited answer and partial result on budget exhaustion. Use a standard framework agent loop if it meets policy and recovery gates.
2. Specialized evidence investigator: explicit plan -> discover inputs -> branch per bounded validation task -> deterministic Data API query -> compare -> evidence assembly -> final answer; optional clarification/HITL, bounded retry, structured output. Distinguish source assertion/value, exact computed value, method and discrepancy; no model arithmetic substituted for verified computation.
3. Later adaptive deep research: evaluate Deep Agents harness for planning, context offload, subagents and summarization. Replace default filesystem/memory/tools with controlled adapters; disable shell and autonomous knowledge writes. Child results carry evidence IDs and limitations; no raw full-corpus propagation. Do not implement multi-agent swarm or generic planning language in baseline.

Agent experiences may use shared session, progress, evidence and working-artifact primitives where useful. Each agent owns its specialized interaction and result presentation, following the [Workbench interaction contract](ui/WORKBENCH-PATTERNS.md). Opening a companion or maximizing an agent must not alter its scope, run or independent work. Chat, forms, wizards and settings depend on the task. User can close browser, resume, cancel, review and inspect partial results. A graph visualization is optional and should depict actual execution, not imply a fixed path for adaptive agents.

## R15: selection and conformance gate
Run a small reproducible spike before freezing agent SDK and before the first production agent. The full gate below remains mandatory for its advanced capabilities and pilot, with initial Q&A staged as R15-A under the owner-accepted split below. The roadmap targets a real initial runtime in MS2, not merely a reference client. Start with leading candidate and test alternatives only on a material failed requirement or language mismatch. Pin dependencies and document licenses. Use fake deterministic model/tool responses for failure injection and a configured real local tool-capable model plus a permitted cloud model on synthetic fixtures for compatibility. For R15-A demonstrate bounded Q&A; for R15-B additionally demonstrate branching analytical run with parallel children and HITL. Record subset evidence; actual rendered replay and consumer acceptance complete at S11 for initial scope. Record resource usage and tool-schema adherence, not just framework demo success.

Mandatory scenarios: kill worker between tool effect and checkpoint, checkpoint and job update, before/after HITL; retry/reconnect without duplicated persisted results; concurrent resume fencing; queue/broker loss; restart and recover with pinned versions; grant revoked during pause or subagent; confidential model/tool and telemetry denial; two parallel agents plus ingestor share cap=1; cancellation with uncertain in-flight request; nested budgets and workspace quotas; malformed tool arguments and model without required capability; exact analytical result with resolved citations; bounded context and checkpoint size; cleanup/retention. Verify UI event replay and final state. A failed gate blocks production integration, not unrelated UI/admin work. No claim of tested runtime until actual evidence exists.

## Accepted staged R15 acceptance
Initial and advanced runtime acceptance are separate; no technical test is implied by the delivery decision. A15 is correspondingly staged: initial runtime conformance versus full advanced conformance. R15-A selects the engine and proves a real bounded Q&A loop for MS2: pinned versions/license, current scope and grants on every call/replay, protected durable session/run/checkpoint state, effect receipts and fencing, restart/reconnect, cancellation and uncertain capacity, shared gateway/tool policy and egress, budgets/quotas/retention, malformed tools, bounded context, actual approved local and permitted cloud compatibility, evidence and final persisted outcomes. Use deterministic failure injection including crash between effect/checkpoint/job updates, concurrent resume, broker loss, revocation and shared admission with other workloads. Use explicitly selected collections with independent queries; a single-collection initial UI requires explicit owner agreement. Initial bounded model/tool loop includes the verified limited exact typed operations from S09.6; advanced analytics, parallel children, HITL and nested budgets require separate validation. Retain explicit scope and reauthorization contracts. R15-B retains the remaining branching/parallel/HITL/nested-budget/analytic and full compatibility scenarios above before those capabilities and pilot. Record exact coverage and deferred tests; initial PASS is not full R15/A15 PASS. Do not freeze advanced SDK contracts based on the first agent alone.

## Official sources (reviewed 2026-12-11)
- https://docs.langchain.com/oss/python/langgraph/persistence
- https://docs.langchain.com/oss/python/langgraph/interrupts
- https://github.com/langchain-ai/langgraph (MIT core)
- https://docs.langchain.com/oss/python/deepagents/overview
- https://pydantic.dev/docs/ai/capabilities/durable_execution/overview/
- https://mastra.ai/docs/workflows/overview
- https://learn.microsoft.com/agent-framework/concepts/workflows/
- https://openai.github.io/openai-agents-python/
These are documented capabilities, not validation of the proposed integration.

The persisted `AgentSession` and `AgentRun` are not browser authentication sessions. Close, expiry and ordinary logout do not cancel otherwise authorized runs. Resume/execute using current durable actor, account, grant and classification checks under the original maximum scope, then independently authorize browser SSE, result/evidence delivery and HITL commands. Never inherit a worker's service credentials as user authority. See [execution](07-EXECUTION.md#identity-and-durable-execution-boundary) and the [R14 matrix](execution/S01.3-R14-DENIAL-MATRIX.md).
