# G004 production UI foundation implementation plan

**For engineering agents:** execute with Superpowers Native using the execution workflow selected at activation. Record the base, actual commands, results, review and owner visual disposition in the existing execution records.

**Goal:** Deliver an accessible, localized and themed production shell in the existing managed app, using the existing live backend health interaction. [G004](../../execution/goals/G004.md) · [ADR-0004](../../../decisions/ADR-0004-EARLY-FUNCTIONAL-FOUNDATION.md)

**Architecture:** Keep `frontend/src/main.tsx` as the entry point and preserve the existing `/api/healthz` contract and managed Vite proxy. Put shared theme, language and shell composition near the application entry. Place health-specific state and presentation in the actual screen. Use current state boundaries and small component adaptations.

### Task 1 — Establish the baseline and design direction

- [ ] On newly activated G004 use `git status --short --branch`, `git rev-parse HEAD`, `make dev-status`, `npm run test:config` and `make check-compose`. Inspect ownership of any listener and follow doc 17. Start the managed app with `make dev-up` if the owned slot is free. Record actual owner address and test slot.
- [ ] Read the product context, G004, ADR-0003/0004/0005, docs 09/13/17 and the live health flow in App.tsx, main.tsx, styles.css, index.html and the existing Vite smoke tests. Write a concise task-understanding check. The project UX Architect advises on the health surface, theme and extensible shell.
- [ ] Compare current compatible Mantine versions, license and React/Vite peer requirements using official docs and package metadata. Pin only the necessary packages to exact versions through npm and review the lock. Confirm the smallest usable EN/RU mechanism and current accessibility expectations before editing.

### Task 2 — Build the production shell around the actual route

- [ ] Extend the existing entry with the selected provider, theme tokens, readable density, visible focus, language metadata and localized labels. Use an ordinary header/main composition with keyboard-accessible theme/language controls. Default locale follows the Russian-first product requirement. Update public metadata and any existing test assertion legitimately affected by localization.
- [ ] Keep live health check, refresh and request-race behavior. Map loading, ready and unavailable responses to accessible feedback and localized text, with bounded diagnostic detail. Route real shell content through its layout without adding future areas or auth UI. Cover applicable status transitions and preservation of the live API smoke in the existing frontend test location.
- [ ] Use actual preview at representative desktop/mobile sizes to show the owner both visual themes and the working refresh. Capture sanitized browser evidence and request a visual disposition before replication or broad utility inventory. Iterate narrowly on feedback. Keep the approved live preview available.

### Task 3 — Verify and integrate

- [ ] Run `npm run build`, `npm run test:config`, `make check-compose`, `make test-lifecycle` and `make test-e2e` with the managed isolated test slot. Preserve exits. Expect a clean build, test contract success and unchanged fixed behavior. Inspect actual production bundle/static assets for private or dev fixture exclusion.
- [ ] In browser, cover EN/RU and both themes, keyboard-only access and visible focus, small-screen layout and 200% zoom, status announcements and an isolated controlled failed health request followed by retry. Confirm healthy state against real backend, development HMR and owner LAN reachability. Verify settings reload according to selected safe preference policy.
- [ ] Obtain independent `ks_quality_engineer` and fresh `ks_ux_architect` browser review. Resolve findings, recheck affected states and include owner visual acceptance. Stage scoped files after checking for secrets/corpus. Commit the reviewed result under repo policy and record base, tests, screenshot paths, actual preview ownership and integrated commit. Stop if dependencies or preview ownership are unresolved or owner visual direction remains unapproved.

### Fresh implementation handoff

Primary Codex model `gpt-6-luna`, reasoning `medium`. Delegate nontrivial frontend integration to `ks_senior_engineer` (`qwen4-max`, medium). Use `ks_programmer` for bounded implementation, `ks_test_runner` for prescribed checks, and independent project QA and UX roles.

> Execute G004 only from the latest reviewed local main. Read AGENTS.md, docs/PRODUCT-CONTEXT.md, FOUNDATION.md, docs/DECISIONS.md, ADR-0003, ADR-0004, ADR-0005, docs/15-MODEL-ROUTING.md, docs/execution/INDEX.md, docs/execution/goals/G004.md and this Superpowers plan, then read the applicable UX, UI and managed environment contracts. Record the actual integrated base SHA, working-tree and preview ownership before activation. Deliver the minimal Mantine-based production shell with the actual G002 backend health workflow, RU/EN and light/dark. Use the project team and keep design and rendered UX review independent. Obtain early owner browser visual direction for the shell, then complete applicable automated and independent engineering and rendered UX acceptance. Preserve fixed managed ports and owner preview. Keep the scope to G004 and its authorized integration. Treat the health screen as a limited verification surface. Stop with evidence and handoff before starting any other goal.
