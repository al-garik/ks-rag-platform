# G001 R12 Environment and Stack Decision Plan

> Historical record. [ADR-0007](../../../decisions/ADR-0007-LIVE-APPLICATION-DELIVERY.md) supersedes any component showcase, prior UI goal or visual-baseline instruction. Technical evidence and decisions remain valid in their actual scope. Use the current ledger and docs 09/13 for live UI delivery.


> **For agentic workers:** Use superpowers:executing-plans for this bounded research goal. Do not start application implementation.

**Goal:** Resolve only the minimum backend/frontend runtime, owner-preview, endpoint-bootstrap and build-context choices needed to start G002 and the first bounded research experiments.

**Architecture:** Select the smallest reproducible application/runtime baseline and pin only the service candidates required by G002 and immediate experiments. Record unresolved technology-specific contracts for their owning research goals; do not decide them prematurely.

**Tech Stack:** Candidates are intentionally open until this goal evaluates them.

**Spec:** docs/execution/goals/G001.md; docs/execution/G000-DECISION-PACKET.md; decisions/ADR-0001-G000-OWNER-DECISION.md.

## Global Constraints

- Development frontend/backend ports are 5173/8080; isolated test frontend/backend ports are 5174/8081.
- Keep database, queue and object service ports internal by default.
- Maintain one stable owner-accessible preview with hot reload.
- Never allocate fallback application ports or stop unknown processes.
- Never expose secrets or private corpus in build contexts, logs, screenshots or research artifacts.
- Preserve existing global Codex provider, approvals and agent configuration.

## Review Focus

- Effective Docker context differs from Git ignore behavior — verify accepted G000 synthetic evidence and rerun only for changed build rules.
- Owner-origin browser transport or HMR cannot work on the fixed ports — verify a bounded end-to-end route.
- Candidate free tier lacks required capabilities — verify exact edition and license restrictions.
- Endpoint bootstrap silently activates or overwrites product config — define explicit import/enablement semantics.
- Installed model aliases or effort settings differ from routing assumptions — inspect effective CLI configuration without printing credentials.

---

### Task 1: Establish the decision baseline — complete

- [x] Read G001, G000 decision packet priority 0, ADR-0001 P4/P5, docs 14-17, and current local runtime/config metadata without opening secret files.
- [x] Record the current Git commit and status; preserve pre-existing modifications.
- [x] List only decisions needed to boot G002, select trusted preview transport and bootstrap endpoint config, and run G005/G007/G009/G010 after G002 provides their services.
- [x] Run `git status --short --branch`; expected: exact base and every pre-existing change listed, with no unexplained files.
- [x] Run `docker version --format '{{.Server.Version}}'` and `docker compose version`; expected: installed engine and Compose versions recorded, or a clear blocker for G002.
- [x] Run `ss -ltn '( sport = :5173 or sport = :8080 or sport = :5174 or sport = :8081 )'`; expected: listener ownership is inspected for each agreed port, with occupied ports documented and no process stopped.
- [x] Run `git check-ignore -v test-corpus test-corpus-results config/model-endpoints.local.env config/model-endpoints.local.json`; expected: each protected path is ignored by an applicable rule.
- [x] Run `git ls-files --error-unmatch test-corpus test-corpus-results config/model-endpoints.local.env config/model-endpoints.local.json`; expected: no protected path is tracked (nonzero exit is the expected result); do not read file contents.
### Task 2: Compare stack and service candidates — complete

- [x] For each viable candidate, record exact version, supported license, maintenance status, required driver compatibility, and relevant free-edition limits.
- [x] Cover backend/runtime and frontend framework/toolchain needed to boot the app, plus candidate pins/licenses for services G002 must start (PostgreSQL, ArcadeDB, ClickHouse and optional Valkey test candidate).
- [x] Shortlist UI component libraries for later capability-specific R11 evidence (historical; see ADR-0007). Leave the final shared component system, queue/wakeup choice (G007), production identity/session contract, Model Gateway/admission (G008/G016), job/event contracts (G007/G017), object-store and later data/SDK contracts unresolved.
- [x] Use current authoritative documentation and source; distinguish documented facts from local capability probes.
- [x] Reject candidates only against a cited requirement; leave Phase 2+ choices open unless needed now.
### Task 3: Verify ports, transport and bootstrap decisions — owner accepted; runtime HMR check is G002

- [x] Inspect listener ownership for 5173, 8080, 5174 and 8081; do not terminate a process.
- [x] Determine the trusted owner-origin route, browser session transport assumptions and Vite HMR path.
- [x] Align the chosen endpoint bootstrap convention with docs 16, example config and README without reading local secret values.
- [x] Record any machine/network prerequisite rather than choosing an unapproved interface or port.
### Task 4: Prove build-context exclusions — complete using accepted G000 C5 evidence

- [x] Inspect the already accepted G000 C5 command, Docker version and synthetic sentinel result for the unchanged root rules; expected: only the public control was exported.
- [x] No rerun required: root context rules are unchanged and accepted G000 C5 evidence is reused.
- [x] Rerun-only assertion is not applicable; no new context experiment was performed.
- [x] Do not inspect or copy actual secrets/corpus into the experiment.
### Task 5: Verify engineering routing capabilities — complete

- [x] Inspect the installed CLI's merged project/global configuration and available model/effort aliases.
- [x] Record effective routing capability only; do not expose credentials or rewrite global configuration.
- [x] Mark unavailable aliases explicitly and propose a narrow project-level alternative only if necessary.
### Task 6: Record and review decisions — complete

- [x] Write the research result and ADR(s) with alternatives, evidence, limitations and consequences.
- [x] Update G001 state/evidence in docs/execution/INDEX.md only after independent review.
- [x] Request independent Luna QA review; use principal_reviewer (configured Sol) only if evidence exposes a consequential architecture/security/integrity conflict.
- [x] Commit only reviewed planning/evidence artifacts and verify staged paths.

**Completion evidence:** Research, commands/results and candidate versions are recorded; no secret values were read into the transcript. The owner accepted ADR-0002 and approved direct LAN Vite access. G001's feasibility decision is complete; G002 owns actual owner-device reachability and HMR acceptance.

**Command expectations:** The literal local inventory commands above are fixed. Candidate metadata checks must record the exact authoritative source URL, page/section, retrieval date, package/image/version query and expected compatibility/license fact when candidates are chosen; do not invent commands before the candidate is selected.

## Execution outcome — 2026-12-11

- Reconciled the exact baseline SHA with Git history; current `main` is clean before evidence edits and the baseline is its ancestor.
- Completed local inventory and authoritative package/image metadata collection. No service image was pulled, no app code was written, no endpoints were probed, and no secret/private corpus values were read.
- Reused the accepted G000 C5 result because root context rules did not change; no synthetic rerun was needed.
- Proposed ADR-0002 and the R12 report were independently reviewed by Luna QA. The initial QA found a PostgreSQL tag/digest mismatch and requested that owner-device verification be represented accurately. The image reference was corrected to `18.7-alpine3.24`; the amd64 child digest is recorded. The owner accepted the recommendations and specified direct local-LAN preview access.
- Vite's current server documentation supports binding to a chosen interface, strict port behavior, and HMR WebSockets on the server. The host interface is up, the agreed ports were free, and the owner approved LAN access. This establishes the proposed route's feasibility; G002 will verify it from the owner's device.
- G001 is complete after owner approval. G002 remains unstarted in this session. Backend and stateful service ports remain internal; no G002 application implementation or service startup occurred.
