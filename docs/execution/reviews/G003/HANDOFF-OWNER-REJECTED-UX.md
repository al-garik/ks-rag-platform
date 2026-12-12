# G003 WIP Handoff: Owner Rejected Product UX

> Historical G003 evidence: owner authorized early research closure. This record describes the archived showcase, not an approved production UI baseline. See [current closure](CLOSURE.md).

Date: 2026-12-11
Status: Awaiting corrective product UX research; G003 is not accepted.
Owner decision: The owner does not approve the current product UX or information architecture. The current color direction and selected component candidates are generally acceptable. The showcase does not adequately represent the intended product structure, domain model, or user workflows. Stop implementation and visual acceptance until revised product UX requirements are available.

## Repository checkpoint

- WIP branch: `research/g003-awaiting-product-ux`.
- Worktree: `/home/igor/projects/ks-rag-platform` (the sole registered worktree at the checkpoint).
- Base commit: `65828ca068e97fd9bb8260a7b421fb6788ef674e` (`docs: record G002 acceptance`, on `main` before branching).
- WIP checkpoint: recorded in the branch commit containing this handoff. It is intentionally not merged into `main`.
- Preserve the current code, research, review records, screenshots, and ZIP as evidence. Do not treat this implementation as accepted or begin G004 from it.

## Modified and uncommitted work at freeze

All changes below were present in the G003 working tree when the owner rejected the UX. They are preserved together on the WIP branch.

Modified tracked files:

- `docs/execution/INDEX.md`
- `docs/execution/goals/G003.md`
- `docs/superpowers/plans/2026-12-11-g003-ui-component-research.md`
- `frontend/src/App.tsx`
- `frontend/src/styles.css`
- `frontend/vite.config.test.mjs`
- `frontend/vite.config.ts`
- `package.json`
- `package-lock.json`

New implementation and research files:

- `frontend/src/g003/ArtifactGrid.tsx`
- `frontend/src/g003/Showcase.tsx`
- `frontend/src/g003/ShowcaseDisabled.tsx`
- `frontend/src/g003/showcase.css`
- `research/G003-R11-CANDIDATE-EVIDENCE.md`

New review records:

- `docs/execution/reviews/G003/independent-qa-review.md`
- `docs/execution/reviews/G003/independent-ux-review.md`
- `docs/execution/reviews/G003/live-browser-checks.md`
- `docs/execution/reviews/G003/workflow-matrix.md`

Visual evidence includes the viewport, candidate, locale, theme, scenario and interaction captures directly under `docs/execution/reviews/G003/`, plus 33 new full-page PNG captures and their index under `docs/execution/reviews/G003/owner-ux-capture-1920x1080/`. The bundled external review archive is `docs/execution/reviews/G003/owner-ux-showcase-1920x1080.zip`.

## Existing showcase implementation

The seven development-only routes are:

- `/showcase/collections` — collection/KU summary, synthetic artifact table, selected-row detail, TanStack or AG Grid candidate.
- `/showcase/research` — synthetic activity beside result/evidence/artifact tabs.
- `/showcase/report` — multi-page semantic table with source, logical and analytical modes and row-linked evidence.
- `/showcase/review` — source/proposal comparison, simulated conflict, batch-impact preview and local Undo.
- `/showcase/jobs` — synthetic job list, selected details, pause/resume/cancel examples.
- `/showcase/models` — synthetic endpoint/model/capacity registry and local field validation.
- `/showcase/plugin` — three-step conditional JSON Schema form using RJSF.

Shared showcase structure includes the navigation rail and workspace/administration sections, language/theme and candidate selectors, development-fixture banners, demo-state controls, and a selected detail/evidence panel where applicable. `ArtifactGrid.tsx` provides TanStack Table + Virtual and AG Grid Community renderers; `Showcase.tsx` contains the scenario fixtures and views; `showcase.css` scopes the showcase styling; `ShowcaseDisabled.tsx` is the production-build replacement.

These are component and interaction spikes, not faithful product workflows. There is no expandable domain hierarchy, implemented dialog, or contextual-menu workflow in the current showcase. Several workspace elements that resemble product controls are disabled or only change local synthetic state. The owner's rejection is about product structure, domain model and workflows; this is not resolved by the technical component comparisons or further polishing of the current layouts.

## Technical findings to retain

- The registry evidence in `research/G003-R11-CANDIDATE-EVIDENCE.md` records exact versions and license identifiers for the primary candidates: Mantine 9.9.1 (MIT), MUI Core 9.6.0 (MIT), TanStack Table 9.3.1 + TanStack Virtual 3.14.34 (MIT), AG Grid Community 37.0.0 (MIT), and RJSF 6.11.1 (Apache-2.0; corrected during checkpoint A). No paid packages are imported in the showcase. These technical findings and candidate comparisons remain reusable; they do not establish an approved product design.
- Mantine and MUI both rendered in the same shell. Both required app-owned layout, spacing and typography. No general accessibility winner was established.
- TanStack is headless and leaves markup, keyboard behavior, ARIA and announcements to the application. The exercised artifact table uses 25-row pagination plus virtualization and a reading-list alternative; it is not a large-page performance benchmark.
- AG Grid Community supplied sorting/filtering and virtualization in the rendered comparison. Its minimum column widths consumed more horizontal space in the captured layout; Enterprise is not installed/imported. Russian vendor strings and full keyboard/accessibility behavior are not fully verified.
- Neither table candidate replaces a source-faithful, span/continuation-aware report viewer. The prototype's semantic report table remains a separate app-owned spike.
- RJSF rendered nested and conditional forms with both Mantine and MUI renderers. Prototype validation/save actions remain local.
- Showcase routes are gated by `import.meta.env.DEV`; the Vite build config aliases the showcase import to the disabled stub. Earlier recorded build output contained the stub without showcase fixtures; the independent QA report correctly says final-tree build/config/e2e reruns were still pending at its review point.
- Recorded browser checks cover report paging/provenance, local model validation, review conflict and Undo, offline snapshot display, TanStack horizontal keyboard scrolling, mobile navigation focus reveal, and Russian labels. See `live-browser-checks.md` for the actual paths and limits.

## Remaining work and acceptance state

G003 is blocked pending corrective product UX research. A fresh session should start by recovering this handoff, the founding product/domain invariants, docs 09/13, and owner-provided revised product UX requirements. Establish the product information architecture, domain concepts and real user workflows before deciding what screens and states the showcase must represent. Do not assume the current seven scenarios or their hierarchy are the correct product structure. The owner has not requested a redesign in this session.

After the revised requirements are agreed, update the G003 scope and acceptance evidence. Reuse the current technical research where still applicable. Any new showcase or visual evaluation requires owner review against the corrected workflows. Do not perform additional visual acceptance against the rejected product structure.

Previously unverified G003 acceptance items also remain open: actual browser 200% zoom; complete keyboard journeys; physical touch behavior; measured contrast; screen-reader/status announcement behavior; assistive-technology/accessibility conformance; exhaustive responsive, theme and locale paths; and final-tree build/config/e2e verification. These are not blockers to this handoff, but they continue to block G003 acceptance after product UX correction.

No production Design System, shell, or product screen is approved by this WIP checkpoint. G004 remains blocked. No tests or implementation work were run as part of this handoff.

## Running development preview and ownership

- Owner preview: `http://192.168.1.12:5173/showcase/collections`.
- Read-only checks during handoff returned HTTP 200 for the showcase page and HTTP 200 with `{"status":"ok"}` from the proxied `/api/healthz` route.
- `.runtime/ownership.json` records checkout `/home/igor/projects/ks-rag-platform`, origin `http://192.168.1.12:5173`, frontend command `npm run dev --host 0.0.0.0 --strictPort --port 5173` (recorded PID/PGID 1063748), and backend command `uv run --locked --directory backend uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload` (recorded PID/PGID 1063746).
- Those recorded PIDs are not visible in this execution namespace (`ps -p` returned no process rows), and `ss` does not expose a process association here. Treat the runtime process entries as historical ownership metadata, not current process-level verification. The preview is responding; do not stop, restart, duplicate, or otherwise interrupt it.

## Limitations and evidence references

- All showcase data and actions are synthetic/local. No product API, authorization, persistence, real provider, job durability, reconnect, or backend workflow is demonstrated.
- The owner's requested 1920x1080 screenshots use a 1920x1080 CSS viewport and full-page capture, so the resulting PNG dimensions exceed 1080px in height where content scrolls. The app appearance was not altered for those captures.
- There are no dialogs, contextual menus, or expandable domain trees in the existing showcase to capture. Their absence is a current coverage limitation, not a product requirement decision.
- Independent UX and QA verdicts remain BLOCKED; see `independent-ux-review.md` and `independent-qa-review.md`. Do not report G003 as accepted.
- The screenshot ZIP and source captures are retained at the paths listed above. No private corpus files or credentials are part of this checkpoint.
