# Corrected B1: mobile legend fix and real 200% zoom verification

> Historical G003 evidence: owner authorized early research closure. This record describes the archived showcase, not an approved production UI baseline. See [current closure](CLOSURE.md).

Date: 2026-12-12. Scope: `frontend/src/g003`, `frontend/tests/demo`, evidence artifacts. Synthetic showcase only; no commits; fixed preview on port 5173 left running; all probe browsers closed.

## 1. Mobile graph legend/guidance clipping — FIXED

Finding (targeted re-review): at 390×844 the legend and interaction guidance sat inside the horizontally scrollable canvas wrapper (366px client / 640px scroll), so "Proposed (dashed)" and the guidance sentence were clipped with no scroll affordance.

Fix (`GraphViews.tsx`, `showcase.css`):
- New inner `.graph-canvas-scroll` frame wraps only the SVG; horizontal overflow is confined to it. Legend, guidance and a new visible mobile scroll hint ("On narrow screens the diagram scrolls sideways inside its frame…", RU equivalent) render outside the scroll frame at full container width.
- Legend is no longer `aria-hidden`; it is readable text for assistive tech.
- The hint displays only ≤700px.

Verified at 390×844 on the fixed preview: all four legend items and the guidance paragraph fit within the viewport (max right edge 378 ≤ 390), document width = 390, scroll frame 366/640 with visible hint; edge click selection, ArrowRight/Home view tabs, selected-row highlight in list, and admin denial (no SVG, no titles) all still pass. Evidence: `evidence/g003-final-fix-graph-mobile-legend-390.png`.

Test: `graph-evidence.test.mjs` "final UX P2: graph page renders a bounded diagram…" now asserts the scroll frame closes around the SVG before legend/hint/guidance, the hint text exists, and the legend is not aria-hidden. `npm run test:demo`: 143 pass / 0 fail. `test:config`: 9/9. `npm run build` succeeds; production JS sentinel grep clean; `git diff --check` clean.

## 2. Real 200% browser zoom — VERIFIED via temporary extension (Chromium)

Method (per owner instruction): isolated temporary MV3 extension using documented `chrome.tabs.setZoom(tabId, 2)` / `chrome.tabs.getZoom(tabId)` (Chrome Extensions tabs API), loaded with `--load-extension` into a throwaway user-data-dir, driven by Playwright over the fixed preview URL. No CSS zoom, no viewport-resize substitute; zoom set once and held while navigating.

Precise environment findings:
- **Google Chrome 158.0.8127.107 (branded): extension loading unavailable.** Chrome logs `WARNING:extension_service.cc] --disable-extensions-except is not allowed in Google Chrome, ignoring.` and the unpacked extension never registers (empty chrome://extensions, no service worker). This is a branded-build restriction, not a probe defect.
- **Chromium 159.0.8154.58 (snap): works**, with two snap constraints handled: extension/profile must live outside /tmp (snap private-tmp) and outside ~/.cache (AppArmor denies SingletonLock there); a home-directory temp dir was used. Playwright's default `--disable-extensions` was removed via `ignoreDefaultArgs`; `--headless=new` used so no window touched the owner desktop.

Measured results (extension `getZoom` + in-page metrics; full JSON in evidence):
- Desktop 1440×900: baseline factor 1, innerWidth 1440, DPR 1 → after setZoom(2): **factor 2**, innerWidth 720, innerHeight 450, **DPR 2**, outerWidth unchanged 1440. This is native page zoom, not a resize.
- At held factor 2: manual reader renders (h1 rewraps), reader ArrowRight tab activation works (Prepared → Original source, `view=source`); collections navigation — all five nav links fit; graph page renders. Screenshots: `evidence/reader-100.png`, `reader-200.png`, `collections-200.png`, `graph-200.png`.
- Mobile 390×844 at factor 2 (innerWidth 195, DPR 2): Navigation menu Enter opens drawer and moves focus into rail; Escape returns focus to the menu button; reader and graph render; all four legend items fit. Screenshots: `mobile-drawer-200.png`, `mobile-reader-200.png`, `mobile-graph-200.png`.
- Reset via setZoom(0) returned factor 1. Every run closed its context and deleted its temp profile (`profileRemoved: true` in all result JSONs); no probe Chrome/Chromium processes remain; owner desktop untouched (headless).

### Defects found by real zoom and fixed

At 390@200% (195 CSS px viewport) the reader and topbar overflowed horizontally (doc 338/246 vs 195). Root causes and fixes in `showcase.css`:
- Topbar controls could not shrink/wrap below content width → `.topbar-controls` wrap + max-width 100%; topbar min-height instead of fixed height.
- Reader page selector select overflowed its grid label → width/min-width 0 on select, min-width 0 on toolbar label and `.reader-toc`.
- TOC grid `minmax(200px,1fr)` forced 200px minimum → `minmax(min(200px,100%),1fr)`; TOC entries wrap (`overflow-wrap: anywhere`).

Re-measured at factor 2: reader doc width 187 ≤ 195, graph doc 187 ≤ 195, drawer open doc 187 ≤ 195; only the intentionally scrollable SVG interior exceeds the frame. Regression at 100%: desktop and 390 collections/reader/graph all doc == viewport, topbar 48px desktop unchanged; graph selection, keyboard tabs and admin denial re-verified.

## Reproducibility

Probe scripts and extension preserved as evidence: `evidence/g003-zoom-probe.mjs` (desktop), `evidence/g003-zoom-probe-mobile.mjs`, `evidence/g003-zoom-ext/{manifest.json,sw.js}`, results `evidence/g003-zoom-probe-results.json`, `evidence/g003-zoom-probe-mobile-results.json`. Run with node + the existing npx Playwright install; requires snap Chromium and a home-dir extension path (script paths reference the removed temp dir; copy `g003-zoom-ext` to a home path and adjust before rerun).

## Limitations

- Zoom verified in headless Chromium 159 (snap), not branded Chrome; branded Chrome refuses unpacked extension loading in this environment (exact warning above). Zoom semantics are the same Chromium engine; a branded-Chrome manual check remains possible for the owner.
- 200% checks covered reader, navigation drawer, collections and graph in EN/light at 1440 and 390; RU/dark at zoom, screen reader, touch and contrast were not exercised. No accessibility conformance claim.
- Independent targeted UX re-review of the legend fix and owner acceptance remain open.
