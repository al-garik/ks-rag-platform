# G004 activation and owner visual checkpoint

## Activation

- Goal: G004 only; Tasks 1–3 and local integration are complete.
- Base: `83991c89b6a677d6cfca07d2bffb18b7c8ec6438` (`main`). The worktree was clean at activation.
- Prerequisites: G002 managed app and fixed preview contract; G003 closed early with research findings accepted and no production mock promoted.
- Current state: the owner accepted the revised Knowledge Workbench direction and minimal foundation on a limited basis. After explicit resume, Task 3 verification and both independent acceptance gates passed, and the result is integrated locally on `main`. This does not grant final UX approval for future workflows.

## Task understanding

Deliver a minimal reusable Mantine production shell around the existing `/api/healthz` workflow. Preserve core platform authority and extension-owned workflows; G004 adds no business navigation or placeholder features. Follow ADR-0003/0004/0005 and docs 09/13/17. Keep server response truthfully scoped to application liveness, retain cancellation/latest-request behavior, default to Russian, and provide keyboard-operable RU/EN and light/dark controls. The owner has granted limited approval of this workbench foundation as a basis to continue. This does not constitute overall usability evaluation or final visual/UX approval of future application workflows. Complete Task 3's applicable verification and separate independent engineering/rendered UX acceptance before locally integrating G004.

## Task 1 evidence

- `git status --short --branch`: clean `main` at activation.
- `git rev-parse HEAD`: `83991c89b6a677d6cfca07d2bffb18b7c8ec6438`.
- `npm run test:config`: PASS, 3/3 fixed-port and proxy configuration checks.
- `make check-compose`: PASS on rerun; all Compose and synthetic build-context exclusion assertions passed. The first sandboxed attempt could not write Docker BuildKit activity under `~/.docker`; the approved rerun completed.
- `make dev-status`: Compose project `ks-rag-dev` healthy. The local runtime ledger records the owner origin as `http://192.168.1.12:5173`, but reports its frontend/backend PIDs as stopped or identity-changed. `ss` showed ports 5173/8080 listening without visible PID attribution, so no process was stopped or replaced. Browser navigation to the recorded origin served this checkout's Vite page and reflected source edits through HMR. Direct `/api/healthz` returned HTTP 200 and `{"status":"ok"}`.
- Mantine: `@mantine/core` and `@mantine/hooks` pinned to `9.9.1`; npm metadata reports MIT and React/React DOM peer range `^19.2.0`, compatible with installed React `19.3.1`. Official Mantine Vite, provider, color-scheme and SegmentedControl documentation was consulted. The initial Context7 docs fetch failed; official Mantine docs and npm metadata supplied the version/API evidence.
- UX Architect direction: compact branded header, explicit locale/theme controls, one main status task, no placeholder navigation, restrained slate/blue-gray tokens, Russian default, and explicit wording that endpoint health does not establish database or platform readiness.

## Task 2 implementation and evidence

- Added the Mantine provider/theme and required Mantine styles at the application root; added responsive shared application bar and main composition, visible focus treatment, and persisted locale/theme preferences.
- Replaced the English-only status copy with RU/EN copy and updated `document.documentElement.lang` and page title when locale changes. Russian is the default.
- Kept `/api/healthz`, AbortController cancellation and latest-request protection. Loading, responding and failed-check states are announced through a polite status region. Network errors use bounded text; healthy status explicitly says only the application health endpoint responded.
- `npm run build`: PASS (TypeScript and Vite production build).
- Browser at `http://192.168.1.12:5173/`: real health state reached `ok` / “Сервер отвечает”. Manual refresh returned to healthy. A controlled network failure produced localized “Проверка недоступна” and the page then reloaded and returned to healthy.
- Browser interaction confirmed RU/EN and light/dark controls; locale changed the document language/title. At 390×844, body width remained 390px and the status/actions wrapped without horizontal overflow. A keyboard pass focused a segmented-control radio and confirmed a 3px visible label outline.
- Production `dist/` review found no private-corpus markers, secret/config filenames, fixture labels or test endpoint references. `git diff --check`: PASS.
- Sanitized screenshots: [desktop RU light](evidence/desktop-ru-light.png), [mobile EN light](evidence/mobile-en-light.png), [mobile EN dark](evidence/mobile-en-dark.png), [mobile RU dark](evidence/mobile-ru-dark.png).

## Owner checkpoint

Open `http://192.168.1.12:5173/` from the owner device. The page checks the live backend automatically. Use the RU/EN control and Light/Dark control in the header, then press “Проверить снова” / “Check again” to repeat the health request. Review the visual hierarchy, compactness, typography, colors/contrast, control clarity, narrow-screen wrapping, and whether the endpoint's limited meaning is clear. No login is required for this existing development health surface.

The recorded preview is reachable and served the edited Vite app, but `make dev-status` cannot currently validate the recorded process identities. Keep the existing preview running; do not restart or stop its listeners during this checkpoint. Full Task 3 acceptance and final integration remain pending explicit owner visual feedback.

## Previous revised owner checkpoint — superseded by latest owner feedback

The owner accepted the restrained palette and neutral styling as a starting direction, but asked that the foundation be evaluated as a long-lived Knowledge Workbench rather than a centered technical page. The owner clarified that shared workbench mechanisms may support optional navigation, workspace regions, inspectors, activity and plugin-owned compositions; these are capabilities to evolve with real workflows, not panels to populate now. Do not reopen G003, build speculative screens, or freeze future IA/plugin UI contracts.

### Implemented boundary and suitability

- `frontend/src/main.tsx` provides global Mantine theme and locale providers. `frontend/src/theme.ts` defines the semantic primary palette and persistent light/dark scheme; `frontend/src/styles.css` defines shared color, typography, spacing and control tokens, visible focus, and reduced-motion behavior.
- `frontend/src/locale.tsx` owns RU/EN selection, persistence and document language metadata. Health-specific copy remains in `frontend/src/EnvironmentStatusPage.tsx`; future shared message catalogs and plugin translation contracts are not implemented.
- `frontend/src/ApplicationShell.tsx` supplies a compact global application bar, skip link, semantic main landmark and an unrestricted React children slot. It has no centered max-width or fixed workspace panel arrangement. `frontend/src/styles.css` makes the main region fill the available shell height without global content padding; full-width or task-specific content can own its layout and spacing.
- `frontend/src/EnvironmentStatusPage.tsx` and `frontend/src/health-status.css` own the liveness request/state, health heading, status surface, page spacing and health-specific responsive layout. The single wide health surface is only the real G004 verification workflow; its composition is not a pattern imposed on other screens.
- The installed `@mantine/core` and `@mantine/hooks` packages provide a broad primitive base; G004 uses only `Button`, `Group`, `Paper`, `Stack`, `Text`, `Title`, and `SegmentedControl`. No notification package or shared service is installed. Dense administrative forms/tables, shared notifications, contextual inspectors, multi-region scrolling, navigation, workspace persistence, and plugin-hosting APIs are not implemented or validated. The present `ApplicationShell` always renders the app bar and preferences; a future screen can be composed outside it at the app boundary if its real workflow requires different chrome. There is no router or shell-variant contract yet.
- Light/dark and RU/EN currently cover the shared bar and health workflow. Responsive evidence covers this surface only; consistent future plugin localization/theme behavior remains an integration requirement, not a proven capability today.

This boundary is suitable as a small starting point for full-width task-owned composition without architectural redesign. It does not claim all future workbench services already exist. No docking framework, dynamic panel manager, speculative application navigation, or plugin UI SDK is added.

### Focused corrections and UX review

- The shell's former global main padding was the only concrete composition restriction. It moved to the health page so a future workflow may use the full available region and set its own padding. The shell frame now fills the viewport height and lets its main slot grow.
- The UX Architect found the revised wide layout clear and responsive, with no blocker in the supplied captures. It identified that distributing the health result, environment and retry action across the full width weakened their relationship; the health-only row now groups them within a bounded content span while leaving the overall work area full width. It also observed that preference labels remain compact and that the captures cannot establish usability of unimplemented workflows.
- Independent UX evidence is source review plus the revised screenshots; this is not Task 3 rendered acceptance. The agent could not independently exercise browser keyboard, failure/retry, zoom or accessibility because its browser profile was occupied.

### Revised visual evidence and owner instructions

Open `http://192.168.1.12:5173/` from the owner device. The page checks the live backend automatically. Use the `RU`/`EN` and `Светлая`/`Тёмная` controls in the application bar, then activate `Проверить снова` / `Check again` to repeat the application-liveness check. Review the initial visual language and composition boundary, not the health screen as a finished dashboard or all future application layouts.

Representative current-source screenshots, captured from the managed preview: [desktop RU/light](evidence/revised-desktop-ru-light.png), [desktop EN/dark](evidence/revised-desktop-en-dark.png), and [mobile RU/light](evidence/revised-mobile-ru-light.png). The live status read `Приложение отвечает`; activating the retry control returned to the same responding state.

The recorded preview was reachable. `make dev-status` still cannot validate the runtime ledger's recorded process identities; do not restart or stop its listeners. The owner later rejected this composition as website-like and requested a panel-oriented foundation and functional application-wide status bar.

## Mandatory UX Architect design consultation

The project-scoped `ks_ux_architect` inspected the current source, live preview, the first centered 1280×720 capture, revised 1440×900 and 390×844 captures, and a live 2560×1080 view. This is a design consultation; it is separate from the independent rendered UX acceptance required at Task 3.

- Finding: the revision increased the health card width without changing the page spatial model. At 2560×1080, the card filled nearly the whole screen while useful status content occupied only its left portion; the app brand and preferences were also separated by the viewport. The shell still had only a header and one main slot, with no functional workbench regions or global status bar.
- Finding: “Development” came from the frontend build mode, not a backend-reported environment, so it did not establish the running service's deployment environment.
- Recommendation: use compact application chrome, a viewport-filling workspace, an intrinsically bounded left-aligned health work panel, and a persistent bottom status bar. The bar is the concise, non-color-only summary of the last real `/api/healthz` check. Activating it focuses the detail panel. Keep retry, scope explanation and failure detail in that panel; do not repeat a second prominent health badge there or imply continuous monitoring.
- Recommendation: additional regions consume space only when populated for an actual workflow. On desktop keep application chrome persistent and let work regions own scrolling where useful; on narrow or short screens allow natural scrolling and preserve access to controls. Leave future navigation, workspace arrangements, plugin UI contracts and agent interaction choices open.

The corrective implementation direction is to use one shared health request/state source, a bounded health work panel, a persistent global status bar and small optional composition points. It removes the build-mode environment label and adds no fictional product content or dynamic panel infrastructure. At this point in the chronology the owner checkpoint was pending; Task 3 remained gated on explicit approval.

## Task 2 owner checkpoint — panel-oriented workbench

Preview: `http://192.168.1.12:5173/`. The page makes one real `/api/healthz` request at load and on retry. The persistent bottom status bar reports the last check as “Последняя проверка: приложение ответило” / “Last check: application responded”; pending and unavailable checks have distinct localized labels. Activating the status button focuses the health detail panel. The panel provides the check time, retry, and explicit statement that database and platform readiness are not checked. It has no second prominent status badge. No development environment label is shown because the frontend build mode does not establish backend deployment environment.

### Source boundary

- [ApplicationShell.tsx](../../../../frontend/src/ApplicationShell.tsx) composes compact application chrome, optional navigation and complementary regions, a main workspace, and the persistent application status region. Empty optional regions are omitted and take no space. It uses a labeled status region rather than a website footer.
- [health.tsx](../../../../frontend/src/health.tsx) owns the single health request, cancellation/latest-request guard, checked-at time and localized summary shared by the panel and status bar. [HealthStatusBar.tsx](../../../../frontend/src/HealthStatusBar.tsx) exposes the keyboard-operable global status action.
- [EnvironmentStatusPage.tsx](../../../../frontend/src/EnvironmentStatusPage.tsx) and [health-status.css](../../../../frontend/src/health-status.css) own the bounded 640px task panel and its spacing. [styles.css](../../../../frontend/src/styles.css) owns the viewport frame, scrolling, optional region composition, compact chrome, tokens, focus, and responsive behavior.
- [locale.tsx](../../../../frontend/src/locale.tsx) and [theme.ts](../../../../frontend/src/theme.ts) keep RU/EN and light/dark shared behavior. Owner-facing requirements are in [09-UX.md](../../../09-UX.md) and [13-UI-STANDARD.md](../../../13-UI-STANDARD.md).

### Rendered spatial review

- At 1440×900, 1920×1080, 2560×1440 and 3440×1440, the workspace fills the viewport between the 57px application bar and bottom status bar. The health panel stays 640px wide at x=29–32px instead of growing with the monitor. The status bar remains 31px high at the bottom, and the main workspace owns vertical scrolling on these desktop sizes.
- At 768×1024 and 390×844, the task panel fits the available width, the status bar has a 45px touch target, and the page has no horizontal overflow. At 1280×500, short-screen layout remains accessible and does not clip the status bar. At a 720×450 effective CSS viewport, the grouped header controls and bounded panel still fit; this is a narrow viewport equivalent, not a direct browser zoom test.
- Geometry inspection across 1440×900, 1920×1080, 2560×1440, 3440×1440, 1280×800, 1024×768, 768×1024, 390×844, 1280×500 and 720×450 found document width equal to viewport width and the status bar within view. In a separate focused check, injected tall content scrolled inside the desktop main region while chrome remained fixed; the narrow document scrolled naturally.
- Primary live preview showed the application responded. The implementation engineer also exercised status-bar focus, keyboard Enter, skip-link focus, controlled failure and recovery, request abort and repeated retry. Primary browser inspection confirmed that activating the status bar focuses `health-detail-panel`.

Task 2 captures from the managed preview: [1440×900 RU/light](evidence/workbench-1440x900-ru-light.png), [1920×1080 EN/dark](evidence/workbench-1920x1080-en-dark.png), [2560×1440 RU/light](evidence/workbench-2560x1440-ru-light.png), [3440×1440 EN/dark](evidence/workbench-3440x1440-en-dark.png), [390×844 RU/light](evidence/workbench-390x844-ru-light.png), and [390×844 EN/dark](evidence/workbench-390x844-en-dark.png). The consultation's pre-correction ultrawide capture is [here](evidence/consultation-before-2560x1080.png).

Focused checks: `npx tsc --noEmit -p frontend/tsconfig.json` PASS; `git diff --check` PASS. Full Task 3 tests and acceptance have not run. Direct 200% browser zoom, production build, and the independent rendered UX acceptance remain for the later acceptance stage.

### Current limitations and gate

The optional navigation and complementary slots are intentionally unpopulated because G004 has no real workflows for them. There is no activity/job panel, router or navigation model, resizable/dockable layout, persistent workspace state, plugin UI SDK, shared notifications service, or specialized business experience. Those composition and service decisions remain with their real owning workflows. The present screenshots demonstrate the shell and real health task, not the finished product or every future layout.

## Owner decision — limited foundation approval (2026-12-13)

The owner accepts the documented Knowledge Workbench direction and the current minimal frontend foundation as a reasonable basis for proceeding with G004. The application still lacks sufficient real user-facing functionality to meaningfully evaluate overall usability, workspace composition or suitability for complex knowledge workflows. This is limited foundation approval and authorization to continue; it is not final visual or UX approval of the future application.

The first substantive UX evaluations will occur in actual identity, administration, model-registry and subsequent knowledge-related workflows. The earlier `ks_ux_architect` work was a design consultation only. Task 3 must obtain a separate independent rendered UX acceptance and independent engineering acceptance.

At decision time, the owner instructed the primary session not to resume execution until the owner explicitly used `/goal resume`; Task 3 had not yet started. The subsequent resume, runtime investigation, focused composition checks, full verification and ultrawide/actual 200% zoom evidence are recorded below. Fixed ports were preserved and unidentified processes were not terminated.

At decision time the managed preview remained running and final integration had not occurred; the later local integration is recorded below.

## Task 3 verification and acceptance after owner resume (2026-12-13)

The owner resumed G004. This section records completion of the G004 verification gate and its limited foundation verdict; it does not approve future application workflows.

### Automated and runtime checks

- `npm run build`: PASS; TypeScript and Vite production build completed.
- `npm run test:config`: PASS, 3/3 fixed-port/proxy checks.
- `make check-compose`: PASS; development/test isolation, fixed resource limits, image pins, and build-context exclusions passed.
- `make test-lifecycle`: PASS, 16/16 lifecycle tests.
- `make test-e2e`: PASS, 2/2 isolated frontend and same-origin health proxy tests; command exited 0 and removed the isolated test containers/network. A concurrent lifecycle cleanup briefly held the lifecycle lock during one status probe; the test process completed and the subsequent status check passed. No process was terminated manually.
- After the timeout, empty-slot, focus and screenshot corrections, the final-source rerun again passed `npm run build`, `npm run test:config` (3/3), `make check-compose`, `make test-lifecycle` (16/16), and `make test-e2e` (2/2, exit 0 with isolated test stack cleanup).
- Production asset scan: PASS; checked bundle files for private-corpus, local endpoint, fixture, and isolated-test markers; none were present.
- `git diff --check`: PASS. Owner LAN preview `http://192.168.1.12:5173/` returned successfully; direct backend `/api/healthz` returned `{"status":"ok"}`.
- Post-test `make dev-status`: PASS. Backend PID 1063746 on 8080 and frontend PID 1063748 on 5173 match their recorded PID, process group, start ticks, command and checkout working directory. The launch ledger commit is `b7f48b1`; current checkout is `83991c8`. The existing frontend serves the current checkout through Vite HMR. Compose services remain healthy. Fixed ports were preserved and unidentified listeners were not stopped.

### Browser and composition checks

- Captured and inspected the real workbench at 1440×900, 1920×1080, 2560×1440, 3440×1440, and 390×844, in representative RU/EN and light/dark combinations. The health work panel stays bounded; chrome and the persistent application status bar remain compact; no horizontal overflow was observed. Evidence is in the `workbench-*` files in this review's `evidence/` directory.
- The direct Chrome 200% zoom check measured a 682×368 CSS viewport at DPR 2. At that actual zoom, the header controls remained reachable, the main work area scrolled independently, the focused detail content remained visible, and the status bar stayed unobstructed. Captures: [200% view](evidence/workbench-actual-200zoom-ru-light.png) and [scrolled 200% view](evidence/workbench-actual-200zoom-scrolled-ru-light.png). A 720×450 CSS viewport check alone is not being used as a substitute for zoom evidence.
- An isolated rendered composition probe populated navigation, main workspace and complementary inspector with tall content. Each region scrolled independently (`scrollTop` 100 in all three); status-bar bottom remained at the viewport bottom. Removing the optional regions restored main width from 880px to the full 1440px with no reserved gaps. The real health surface remained bounded at the desktop and ultrawide sizes.
- Keyboard and status interaction checks reached the skip link, retry and status action; Enter on the status action focused the health detail panel with visible focus. The localized accessible name includes the confirmed status and the details action. Controlled health request failure produced the unavailable state; retry recovered. Light/dark and RU/EN preference behavior and document language metadata were checked.
- A later held-request probe delayed `/api/healthz` for 12 seconds. The 10-second client deadline produced the localized timeout detail and unavailable status, left retry enabled, and retry recovered through the real endpoint. Keyboard Space retained retry focus during the pending check; activating the status action moved focus to the detail panel and the eventual timeout did not steal that focus.
- The status bar reports only the last confirmed application response, pending check or unavailable check. It does not imply database health, continuous connectivity or full platform readiness. The health page remains one bounded real verification workflow, not a prescribed workspace layout.

### Independent acceptance

- `ks_quality_engineer`: after an additional review found the missing stalled-request deadline and boolean-valued empty slots, both findings were corrected. The focused engineering re-review **PASS** covered the 10-second timeout/state mapping, omission of null/boolean optional slots, runtime ownership, test and build evidence, and truthful pending-integration record. A held request was exercised in-browser; neither correction has a dedicated automated regression test. The engineer judged this focused browser/source evidence sufficient for the re-review. Earlier quality review covered status interaction, short-height scrolling and production asset exclusion.
- A separate `ks_ux_architect` rendered review: an initial limited-foundation **PASS** was followed by a timeout-flow review that found focus loss when Mantine disabled the retry action. The retry button now stays actionable and exposes `aria-busy` during the check; the persistent status bar announces pending state. The fresh UX follow-up **PASS** verified Space in EN and Enter in RU, focus retention during timeout, focus remaining on the status action/details after the user moved there, timeout recovery, and live health retry. It inspected the desktop/ultrawide/mobile renders and both themes/locales. The reviewer identified a locale mismatch in the mobile screenshot; that capture was replaced with a verified EN/dark screenshot in [390×844 EN/dark](evidence/workbench-390x844-en-dark.png). The actual 200% evidence comes from the coordinator's browser run and was inspected by the reviewers, not independently repeated by them. Contrast and screen-reader announcements were not formal audits.
- The prior mandatory `ks_ux_architect` design consultation is distinct from this rendered acceptance. The owner's decision remains limited foundation approval; first substantive UX evaluations remain assigned to actual identity, administration, model-registry and knowledge workflows.

### Remaining boundary and integration

All material engineering and rendered UX findings are resolved; the latest independent engineering and UX reviews passed for the limited foundation. Optional navigation/inspector slots have focused populated/unpopulated composition evidence but are intentionally empty in the actual app. There is no activity panel, router/navigation model, resizable docking, workspace persistence, plugin UI SDK, shared notifications service, or simulated business functionality. These remain deferred until real workflows establish requirements. The English/dark mobile capture was replaced after review found its earlier version was Russian despite the filename.

### Local integration

- Integrated accepted G004 implementation and evidence locally on `main`: `12fffdcb5103409db616fe06f39e10e74bc53816` (`feat(ui): establish minimal knowledge workbench foundation`), based on reviewed main `83991c89b6a677d6cfca07d2bffb18b7c8ec6438`.
- Final `make dev-status` after integration reports the same recorded backend/frontend process identities and healthy Compose services. Preview remains at `http://192.168.1.12:5173/`; no remote push occurred.
- G004 closes with limited foundation approval only. The first substantive UX evaluations remain for actual identity, administration, model-registry and subsequent knowledge workflows. The exact next proposed goal is G005, ArcadeDB namespace capability research; it is not started here.
