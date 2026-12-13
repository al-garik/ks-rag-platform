# G026 Workbench Blueprint Task Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to execute this plan task-by-task. This is a design goal, not an implementation plan for production software.

**Goal:** Obtain owner approval of an inspectable, coordinated interaction and visual direction for the role-aware Knowledge Workbench and a bounded G027 implementation scope.

**Architecture:** Product, System and UX Architects jointly trace the same journeys across core-owned context, authorization, knowledge and job services and independently shaped plugin workspaces. Produce a small set of synthetic design-time visual references plus a concise interaction contract grounded in actual G004; no functional backend simulation or comprehensive mock application.

**Tech Stack:** Existing G004 React/Mantine application as a visual and implementation baseline; choose the smallest inspectable reference medium appropriate to the design, without selecting new production dependencies.

**Spec:** `docs/execution/goals/G026.md`; owner-accepted `decisions/ADR-0006-INCREMENTAL-PRODUCT-DELIVERY.md`; `docs/09-UX.md`, `docs/13-UI-STANDARD.md`.

## Global constraints

- The owner approved this task plan on 2026-12-13, including the sequential Task 2A/2B adjustment. G026 is activated from `0202cc4c4f01db7da80b8cda6714dc20ea72936b`; Task 1 is complete and the owner accepted Task 2A on 2026-12-13, approving B with A knowledge and administration semantics carried forward. The intermediate approval prerequisite for Task 2B is met; the owner explicitly stops this execution before Task 2B; final visual approval after independent review is a separate checkpoint. Neither visual approval is granted by task-plan approval.
- Read `AGENTS.md`, `FOUNDATION.md`, `docs/PRODUCT-CONTEXT.md`, `docs/DECISIONS.md`, `docs/execution/INDEX.md`, `docs/execution/MS2-DELIVERY-PATH.md`, G026/G027, docs 09/13/14/17, ADR-0005/0006, G004 goal and `docs/execution/reviews/G004/ACTIVATION.md`, and actual `frontend/src/App.tsx`, `ApplicationShell.tsx`, `styles.css`, locale/theme/health modules. Read relevant knowledge/plugin/security contracts when resolving their handoffs.
- G004's implemented health workspace, local theme/locale and status are real; role-aware navigation, business data, identity, registry, plugin applications and jobs are not. Do not label synthetic references as working product behavior or security evidence. No fake production auth, simulated business success, new backend, comprehensive mock, generalized docking manager, SDK, new technology selection or G027 implementation.
- Use English in artifacts, EN/RU labels and light/dark examples as needed for fit. Use synthetic, non-clinical data and contrast a structured report/cell evidence with document/span evidence at contract level. The clinical corpus is only later validation.
- User interactions and component patterns must be inspectable, not prose-only or a health-page extension. No production business workflow is required or permitted in this design goal.
- Use configured project roles without model overrides, no subdelegation unless authorized. The coordinator reconciles; the design authors and independent UX reviewer must be different contexts.

## Review focus

1. Platform admin lacks implicit collection read; separate platform role from current collection-specific rights, and demonstrate changed/revoked access without exposing content.
2. Library -> related source -> evidence -> agent -> return must preserve appropriate context and recheck authorization; missing, ambiguous, stale or revoked evidence is honest.
3. Setup/invitation, account preferences, user/team/role administration and model save/activation/operation verification are distinct states; opening an invite does not consume it and credentials remain write-only.
4. A non-chat plugin owns its task layout; core owns shared jobs/status and standard knowledge access. Confirm return path, pending versus confirmed job state and unavailable plugin behavior.
5. Dense lists/forms and evidence remain usable at normal, ultrawide and narrow widths, EN/RU, both themes and with clear focus/keyboard paths; references do not claim implemented accessibility acceptance.

## Files and ownership

- Create `docs/execution/reviews/G026/blueprint.md`: concise interaction contract, shared/task-owned regions, navigation/settings model, journey-to-reference matrix, role/capability states, owners, transitions, limits and G027 boundary.
- Create `docs/execution/reviews/G026/references/` with a small, labeled set of inspectable visual references and a manifest in `blueprint.md` giving paths, viewport, scenario, state and synthetic-data notice. Use static images or isolated design-time files, not a production route or comprehensive mock.
- Create `docs/execution/reviews/G026/REVIEW.md`: independent UX findings and their resolution; product/system cross-review, remaining decisions, owner checkpoint and actual evidence.
- Update `docs/execution/goals/G026.md`, `docs/execution/INDEX.md` and this plan only for actual status, SHA, review results and owner decision. No other changes without a task-specific justification.

## Task 1: baseline and coordinated journey contract

**Roles:** Coordinator plus `ks_product_architect`, `ks_system_architect`, `ks_ux_architect`; use Knowledge/Plugin Engineers only for specific unresolved contracts. Product and System participate in the same review of UX artifacts, and the authors explicitly exchange and reconcile findings.

- [x] Inspect Git status and latest integrated base; preserve all owner changes and confirm planning amendment is included. Record exact base SHA and existing status in the review record. If the task plan is not owner-approved or a material conflict exists, stop.
- [x] Inspect G004's real shell/status/preferences and previous limited acceptance. Document what exists and does not, without reopening G003 or G004.
- [x] Agree five shared journeys: (1) local bootstrap, login, invite and recovery; (2) admin people/roles/teams/invitations and model configuration, activation and verification; (3) authorized collection -> KU -> artifact -> related document -> evidence with contextual rights; (4) scoped agent -> citation -> return including revocation and replacement; (5) distinct plugin task -> job status/reconnect -> return, with preferences reachable from both ordinary and admin contexts.
- [x] For each, record actors, entry/exit, meaningful visible rights, current authority, main state changes, denied/unavailable/recovery states, contextual handoff and owning future goal. Check a platform admin without collection read and a contrasting structured report evidence locator. Product, System and UX Architects exchange this same draft and reconcile contradictions; record unresolved decisions rather than inventing authorization or future feature contracts.
- [x] Check the matrix covers all five review-focus risks. Output: concise draft `blueprint.md`, with any material architectural contradiction escalated to owner before dependent design.

## Task 2A: primary visual direction

**Roles:** `ks_ux_architect` leads visual references; Product and System Architects inspect the same artifacts against Task 1; coordinator integrates. The design author is not the independent reviewer in Task 3.

- [x] Produce a small coordinated set of actual visual references showing the ordinary user's workbench, the administrator's workbench, and representative knowledge-library and administrative list/detail compositions. Establish global navigation, contextual regions, workspace organization and status bar. Show appropriate standard and ultrawide use with realistic density.
- [x] Product, System and UX Architects inspect and reconcile their findings on these same references; record decisions, unresolved concerns and reference paths in `blueprint.md` and `REVIEW.md`.
- [x] Present the actual primary visual artifacts to the owner. Stop and record the intermediate decision; do not expand the remaining reference sets or start Task 2B until the owner explicitly approves the primary direction. Revise and re-present if requested. This checkpoint does not approve the complete blueprint or authorize G027.

## Task 2B: complete visual blueprint

**Prerequisite:** Explicit owner approval of Task 2A's primary visual direction. The same architects complete and reconcile the remaining references; Task 3 remains an independent final review and owner checkpoint.

- [ ] Produce five coordinated reference sets mapped to the journeys above. Sets may share frames; explicitly show ordinary and admin workbench, setup/login/invite, contextual collection rights, personal/admin settings, users/roles/teams/invitations, model registry, library/KUs and evidence, non-chat plugin-owned application, jobs/status and scoped agent. Include concrete list/table, form/help, menu, dialog/confirmation, feedback and loading/empty/error/recovery patterns at realistic density.
- [ ] Show the same dense library/evidence and admin composition at 1440x900 and an ultrawide 3440x1440; annotate treatment at 1920x1080 and 2560x1440 and a narrow composition. Demonstrate where extra space helps rather than stretching forms, and compare in-place evidence inspection with a dedicated view and return path. Include long RU text, both themes, and annotated keyboard/focus paths.
- [ ] Label scenario, synthetic data, state and future owner on references. Ensure references provide real visual composition and interactions, not a written description, generic research survey or runnable fake backend. Include standard component patterns and independently shaped plugin workspace; no requirement that every plugin use one layout.
- [ ] Reconcile Product/System/UX comments on the same references and update the journey matrix and bounded G027 scope. For currently real navigation, name only actual status/preferences; use isolated references for future role-aware layout and interactions, without claiming business surfaces exist.

## Task 3: independent review and owner visual checkpoint

**Roles:** Fresh independent `ks_ux_architect` context, independent Product/System review of contracts, coordinator for disposition. This does not substitute for G027 rendered functional acceptance.

- [ ] Independent UX reviewer inspects actual references against all five journeys, realistic density, roles, viewport/theme/locale coverage, focus paths, failures, context continuity and G027 boundary. Record artifact, viewport, reproduction, severity and expected outcome in `REVIEW.md`; no passing based only on prose.
- [ ] Product and System reviewers assess the same references for effective permissions, content leakage, current authorization, heterogeneous identity/evidence, core/plugin boundaries and the immediate vertical outcomes. Record findings and reconcile with UX. Resolve material findings and repeat affected review.
- [ ] Verify every reference path exists, opens in its selected medium, is labeled synthetic, and maps to the matrix. Review at least the standard and ultrawide actual visual artifacts. Record commands used (for example `git diff --check` and `git status --short`) and explicit PASS/FAIL/BLOCKED/NOT RUN for each criterion. This is design review, not runtime or accessibility conformance.
- [ ] Present the owner the actual reference set, comparison choices, concise interaction contract, limits, independent findings and proposed G027 boundary. Request explicit visual-direction approval; record the decision and any revisions. Do not mark accepted or start G027 until approval and required independent reviews are complete.
- [ ] After owner approval and review, verify staged paths/content and secret/private-corpus exclusion, commit only the reviewed design artifacts on the latest integrated local base, and update the ledger with the actual SHA. Integrate locally under `docs/14-DELIVERY-WORKFLOW.md`; no push. If owner changes are still uncommitted, preserve them and coordinate a scoped integration rather than staging or committing them indiscriminately.

## Stop and resource conditions

This is one bounded design goal, not a technology survey or full product design. Aim for five coordinated reference sets and one concise contract; reuse frames when they cover multiple states. The 30-90 minute target is a heuristic, not a hard deadline; split sequentially only if the complete approved outcome remains intact. Stop and record a blocker for missing owner task-plan approval, unavailable mandatory architect/reviewer, required changed authorization/storage authority, unsafe disclosure, missing access to inspectable reference artifacts, an unresolved material product/system/UX contradiction, or two unsuccessful corrections. Escalate only the focused decision; do not silently narrow coverage. No new ports or external services without applicable authorization. If a browser preview is used, follow docs 17 fixed port and process ownership rules; do not stop unrelated processes. Owner visual approval and later technical/functional acceptance remain separate.
