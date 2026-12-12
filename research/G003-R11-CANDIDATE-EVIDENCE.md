# G003 / R11 component candidate evidence

**Closure note, 2026-12-12:** This is the preserved historical research snapshot, not the current decision or an approved product UI. The owner accepted Mantine as the primary starting direction and both AG Grid Community and TanStack Table/Virtual where appropriate, and authorized early G003 research closure. RJSF and other specialized candidates remain provisional. Exact package versions and licensing must be rechecked at adoption. The rejected showcase, routes and screenshots mentioned below are archived at research commit `4a83849e32372cbfe0d42380ad0f31942c802006`; they are not present or running from this main checkout. See [G003 closure](../docs/execution/reviews/G003/CLOSURE.md) and [ADR-0003](../decisions/ADR-0003-G003-UI-RESEARCH-CLOSURE.md) for the current disposition and limitations.

Status: owner inspection packet prepared 2026-12-11; G003 acceptance remains incomplete. This does not select or owner-approve a production component system. Exact package metadata was checked against the npm registry; license texts and feature boundaries were checked through the official repositories/documentation linked below. Actual rendered fit was evaluated in the single G002 showcase.

## Component foundations

| Candidate | Exact candidate | License / free boundary | Confirmed fit and constraints |
|---|---|---|---|
| Mantine | `@mantine/core` 9.9.1; `@mantine/hooks` 9.9.1 | MIT; no separate paid component tier identified in the official project docs. | Complete styled React component foundation with theme customization, input errors, modal/drawer labels and accessible component patterns. Registry requires React/ReactDOM `^19.2.0`; this project uses React 19.3.1. Core UI localization is mainly app-owned labels/props; dates require a date locale/provider if `@mantine/dates` is used. It has no first-party operational data grid. Styling remains customizable but should be rendered against the project's compact density before selection. |
| MUI Core | `@mui/material` 9.6.0 | MIT. MUI Core is distinct from MUI X packages, whose advanced features have package-specific licenses/paid tiers. | Broad styled React foundation, theme overrides, component locale bundles and accessible primitives. Emotion peers are required in the installed experiment (`@emotion/react` 11.14.0, `@emotion/styled` 11.14.1); registry lists `@mui/material-pigment-css` as an optional peer. The default Material visual language requires deliberate overrides to meet the restrained compact workspace. Accessibility report is draft/partial, not independent proof of WCAG 2.2 AA. |

The registry confirms the versions and license identifiers above, and installation/build on React 19.3.1 will provide practical compatibility evidence. Current Context7 documentation explicitly reported no version-indexed pages for Mantine 9.9.1 or MUI 9.6.0 and served current docs instead; API examples are guidance, not proof of those exact releases. The actual component behavior in the spike is the version-specific evidence.

Official sources: [Mantine license](https://github.com/mantinedev/mantine/blob/master/LICENSE), [Mantine about](https://mantine.dev/about/), [Mantine themes](https://mantine.dev/theming/theme-object/), [Mantine accessibility](https://mantine.dev/core/modal/); [MUI license](https://github.com/mui/material-ui/blob/master/LICENSE), [MUI localization](https://mui.com/material-ui/guides/localization/), [MUI X licensing](https://mui.com/x/introduction/licensing/), [MUI accessibility report](https://github.com/mui/material-ui/blob/master/docs/data/material/getting-started/accessibility/accessibility.md).

## Operational table candidates

| Candidate | Exact candidate | License / free boundary | Confirmed fit and constraints |
|---|---|---|---|
| TanStack | `@tanstack/react-table` 9.3.1 + `@tanstack/react-virtual` 3.14.34 | Both MIT; no paid tier identified. | Headless table state and virtualizer separate data logic from markup. Official docs describe manual/server pagination and virtualization of the table's row model. This permits tight visual, semantic and locale control; the application owns cell rendering, keyboard behavior, ARIA, focus, announcements, empty/loading states and much of grid behavior. Version 9 has a changed opt-in feature API, so v8 examples must not be copied blindly. |
| AG Grid Community | `ag-grid-community` 37.0.0 + `ag-grid-react` 37.0.0 | Community packages MIT; `ag-grid-enterprise` is commercial. | Community includes core sorting, filtering, pagination, editing, custom components and virtualization. Enterprise-only features include server-side row model, grouping, pivoting, aggregation, master/detail, Excel export, range selection, tool panels and Set Filter. Community has row and column virtualization. Locale text is configurable and a Russian locale package exists, but vendor-provided translations are not guaranteed accurate. The component brings a strong spreadsheet-like interaction model; deep styling and complex report semantics need separate evaluation. |
| MUI X Data Grid Community (conditional alternative) | `@mui/x-data-grid` 9.19.0 | MIT Community; Pro/Premium features are paid. | Official free-tier docs cap virtualization at 100 rows; column pinning, multi-filter and multi-sort are Pro; grouping and Excel export are Premium. This cap makes it a weak default for the platform's large datasets unless server paging and the cap prove acceptable in actual use. Consider only if MUI visual integration materially outweighs the grid limit. |
| Mantine DataTable (conditional alternative) | `mantine-datatable` 9.9.2 | MIT, third-party project. | Provides async data, pagination, sorting, nested rows, grouped headers and related table controls. No built-in large-data virtualization capability was verified in this source pass, so do not equate it with a virtualized grid. Consider for ordinary paged artifact lists only if Mantine is selected. |

AG Grid Community's v37 docs expose `CellSpanModule`/column span, but the verified behavior merges adjacent equal values and spans cannot cross pinned regions; this does not establish arbitrary report-layout fidelity. TanStack Table v9 lists cell spanning but leaves actual markup and accessibility to the application. Neither replaces a source-faithful, span/continuation-aware semantic report viewer. Preserve the separate viewer direction in docs 09 and test actual report structure before any contract is frozen.

Official sources: [TanStack Table license](https://github.com/TanStack/table/blob/main/LICENSE), [TanStack Virtual license](https://github.com/TanStack/virtual/blob/main/LICENSE), [TanStack features](https://tanstack.com/table/latest/docs/guide/features), [TanStack virtualization](https://tanstack.com/table/latest/docs/guide/virtualization); [AG Grid license](https://github.com/ag-grid/ag-grid/blob/latest/LICENSE.txt), [Community vs Enterprise](https://www.ag-grid.com/react-data-grid/licensing/), [row models](https://www.ag-grid.com/react-data-grid/row-models/), [virtualization](https://www.ag-grid.com/react-data-grid/dom-virtualisation/), [localization](https://www.ag-grid.com/react-data-grid/localisation/), [row spanning](https://www.ag-grid.com/react-data-grid/row-spanning/); [MUI X licensing](https://mui.com/x/introduction/licensing/), [MUI X virtualization](https://mui.com/x/react-data-grid/virtualization/), [MUI X pagination](https://mui.com/x/react-data-grid/pagination/); [Mantine DataTable license](https://github.com/icflorescu/mantine-datatable/blob/main/LICENSE), [feature docs](https://icflorescu.github.io/mantine-datatable/).

## Forms and extension-provided UI

`@rjsf/core` 6.11.1 is Apache-2.0. Official theme packages exist for both candidate systems: `@rjsf/mui` and `@rjsf/mantine` 6.11.1. RJSF supports nested schemas, conditional `dependencies`, `oneOf`/`anyOf`/`allOf`, and custom fields/widgets selected through JSON-safe UI schema names. This is a credible path for plugin-declared forms with reviewed compiled extension slots; arbitrary plugin JavaScript is not implied or allowed by this finding. The spike still needs to exercise localized labels, nested validation, conditional fields, wizard composition, default/inherited markers and extension styling.

JSON Forms 3.9.0 is MIT and provides conditional UI-schema rules. Its official renderer sets include Material (MUI) and unstyled vanilla, but no official Mantine renderer was found in the candidate report. That is additional integration work if Mantine is selected. The extra UI schema is a separate authoring surface for plugin authors.

Official sources: [RJSF license](https://github.com/rjsf-team/react-jsonschema-form/blob/main/LICENSE.md), [RJSF dependencies](https://rjsf-team.github.io/react-jsonschema-form/docs/usage/dependencies/), [RJSF custom widgets/fields](https://rjsf-team.github.io/react-jsonschema-form/docs/advanced-customization/custom-widgets-fields/), [JSON Forms license](https://github.com/eclipsesource/jsonforms/blob/master/LICENSE), [JSON Forms rules](https://jsonforms.io/docs/uischema/rules), [JSON Forms renderers](https://jsonforms.io/docs/renderer-sets/).

## Graph candidates

The registry confirms `cytoscape` 3.35.1 and `sigma` 4.0.6, both MIT. Cytoscape's inspected renderer source has mouse/touch interaction and modifier-key multi-select but no node/edge keyboard navigation or ARIA roles; its performance guide says graph size, complex styles, edge count and canvas pixel ratio affect rendering. Sigma is built on graphology and renders through WebGL with camera/rendering settings; the inspected official docs do not establish keyboard or screen-reader support. The available Context7 pages reference repository `unstable`/`main`, not those exact package tags, so the precise release-level accessibility claims remain unverified. A semantic, keyboard-operable list and evidence panel are therefore required alongside any visual graph. G003 does not choose either graph library from docs alone; a bounded subgraph/list remains a specialized future component and should be tested only if that view is included in G004's scope.

Official sources: [Cytoscape license](https://github.com/cytoscape/cytoscape.js/blob/unstable/LICENSE), [Cytoscape performance](https://js.cytoscape.org/#performance), [Cytoscape renderer input source](https://github.com/cytoscape/cytoscape.js/blob/unstable/src/extensions/renderer/base/load-listeners.mjs), [Sigma license](https://github.com/jacomyal/sigma.js/blob/main/LICENSE), [Sigma settings](https://www.sigmajs.org/docs/typedoc/sigma/src/classes/Settings/), [Sigma graph/rendering overview](https://www.sigmajs.org/docs/).

## Primitives and specialized viewers

- `react-aria-components` 1.23.0 (Apache-2.0) is an unstyled interaction/accessibility layer with a locale provider and broad screen-reader/input testing. It still requires a complete token, density, form and component visual system; it is a useful selective primitive, not a complete primary design system for this product.
- `radix-ui` 1.8.4 and `@radix-ui/themes` 3.3.0 (MIT) provide accessible behavior primitives and an optional visual layer. Radix primitives are unstyled and therefore require more custom design-system work than either primary candidate.
- The G001 shortlist also includes Cytoscape.js 3.35.1 or Sigma.js 4.0.6 (MIT) for bounded graph neighborhoods, `pdfjs-dist` 6.5.438 (Apache-2.0) for source rendering, and Monaco 0.58.0 (MIT) for read-only code. These are specialized, optional tools; verify exact feature, bundle and keyboard behavior only for an integrated scenario that needs them. A graph must retain an accessible list alternative, and source viewers must bind to evidence locators. Do not select any of them merely from license or docs claims.
- Report inspection remains a distinct semantic HTML/span-aware component because physical table spans, repeated headers, fragment continuation and evidence locators differ from ordinary operational grid needs.

## Reproducible registry verification

The G001-pinned package versions were queried from the npm registry with:

```sh
npm_config_cache=/tmp/g003-npm-cache npm view @mantine/core@9.9.1 version license peerDependencies --json
npm_config_cache=/tmp/g003-npm-cache npm view @mui/material@9.6.0 version license peerDependencies --json
npm_config_cache=/tmp/g003-npm-cache npm view @tanstack/react-table@9.3.1 version license --json
npm_config_cache=/tmp/g003-npm-cache npm view @tanstack/react-virtual@3.14.34 version license --json
npm_config_cache=/tmp/g003-npm-cache npm view ag-grid-community@37.0.0 version license --json
npm_config_cache=/tmp/g003-npm-cache npm view @mui/x-data-grid@9.19.0 version license --json
npm_config_cache=/tmp/g003-npm-cache npm view @rjsf/core@6.11.1 version license --json
```

All returned the requested exact version and license identifier. The project install additionally resolved and locked the exact direct development packages in `package.json`/`package-lock.json`; full version-specific capability evidence comes from the running showcase and browser review, not registry metadata. No runtime, private corpus, or secret data was used.

## Rendered browser comparison and provisional recommendation

The seven scenarios run inside G002's single Vite preview at `http://192.168.1.12:5173/showcase/<scenario>`. All records are generated locally in `Showcase.tsx`; the route is DEV-only and the production Vite build aliases its lazy import to a 40-byte `ShowcaseDisabled` chunk. No product API is called. The selected candidate controls preserve locale, theme and grid settings in the route query.

Direct owner-inspection routes:

- `http://192.168.1.12:5173/showcase/collections` — collection/KU exploration and grid candidates.
- `http://192.168.1.12:5173/showcase/research` — agent research workspace, evidence and working artifacts.
- `http://192.168.1.12:5173/showcase/report` — multi-page semantic report and row-linked evidence.
- `http://192.168.1.12:5173/showcase/review` — immutable source, editable interpretation and conflict flow.
- `http://192.168.1.12:5173/showcase/jobs` — long-running job states and legal command transitions.
- `http://192.168.1.12:5173/showcase/models` — model/endpoint/pool registry with local-only edit validation.
- `http://192.168.1.12:5173/showcase/plugin` — nested conditional RJSF configuration wizard.

Add `?locale=ru&theme=dark` for the Russian/dark presentation; `?state=offline` shows a retained synthetic snapshot and local reconnect control. Candidate selectors are visible in the showcase. These URLs are owner-accessible development fixtures, not product features.

### Comparable 1440x900 screenshots

The four collection captures use the same synthetic 550-row dataset, first page, light theme, English locale and selected record:

- `docs/execution/reviews/G003/collections-en-light-mantine-tanstack-1440x900.png`
- `docs/execution/reviews/G003/collections-en-light-mantine-ag-1440x900.png`
- `docs/execution/reviews/G003/collections-en-light-mui-tanstack-1440x900.png`
- `docs/execution/reviews/G003/collections-en-light-mui-ag-1440x900.png`

The wide shell, detail pane and fixture data remain consistent. Mantine and MUI both render the primary workflows in the same shell; the main differences in this slice are compact control styling and the degree of styling integration, not missing capability. The comparison does not establish a general accessibility or maintenance-cost winner. Mantine's CSS-variable theme aligned with the prototype's compact controls with less visible Material-specific styling. Both foundations required shared app-owned layout, spacing and typography rules.

TanStack renders a semantic table with app-owned sort controls, a 25-row page, the TanStack Virtual window, and an alternative reading list. This permits the five display columns and dense 34px row treatment in the 1440px view. The virtualizer currently covers only a paged set of 25; no throughput or large-page benchmark was run. Its keyboard behavior, ARIA and announcements remain application responsibilities. The HTML table and reading-list alternative provide a testable starting point, not verified WCAG conformance.

AG Grid Community renders the same first-page rows with native sorting/filter affordances and its own row virtualization. In the equal-width 1440px detail layout, its minimum column widths leave fewer columns visible than TanStack; horizontal scrolling and its built-in filter strings need focused keyboard/RU review. Dark-theme colors required explicit shared theme parameters and a scoped odd-row override. No Enterprise package or feature is installed or imported. No paid feature is necessary for the behavior shown in this prototype.

### Scenario evidence

Settled light/English desktop captures for the representative workflows are `collections-en-light-1440x900.png`, `research-en-light-1440x900.png`, `report-en-light-1440x900.png`, `review-en-light-1440x900.png`, `jobs-en-light-1440x900.png`, `models-en-light-1440x900.png` and `plugin-en-light-1440x900.png`. A Russian/dark/narrow review view is `review-ru-dark-390x844.png`; a Russian/dark MUI + AG Grid comparison is `collections-ru-dark-1440x900-mui-ag.png`; Russian job/model views are also in the same folder. The collection view was captured at 1920x1080, 1440x900, 1280x800, 1024x768, 768x1024 and 390x844; every capture is an actual browser viewport, not a responsive screenshot generated by CSS emulation. The owner browser remained on the managed G002 preview.

The collection detail fields now derive from the selected synthetic row; keyboard Enter on an artifact row updates its detail and retains focus. Job details derive from the selected job; the local Cancel action enters `Cancelling` and disables further command buttons. Model endpoint/model/pool details derive from the selected registry row; local edits persist in the selected fixture state and validation parses the URL, allows only HTTP(S), and makes no endpoint call. Report paging uses contiguous zero-based indexes, with browser inspection confirming page 1 indexes 0–19 and page 2 starting at 20; the selected evidence excerpt follows the selected report row. The review conflict blocks accept and batch apply until a local reload action clears the conflict fixture; the checkbox drives the preview, local draft apply and Undo. The plugin scenario renders nested JSON Schema settings through the Mantine and MUI RJSF renderers. Loading, empty, error, stale, offline, unauthorized, missing, degraded and partial-result examples are separate labeled local fixtures; retry/reconnect changes only fixture state and is not transport evidence. Live browser checks confirmed these paths, RU copy for research activity and review batch actions, offline data display, and keyboard horizontal scrolling of the TanStack grid at a 768px viewport width.

### Provisional recommendation for owner review

Use **Mantine 9.9.1** as the provisional primary styled component foundation, with app-owned tokens and layout patterns, and **RJSF 6.11.1 with the Mantine renderer** for declarative agent/plugin configuration. Use **TanStack Table 9.3.1 + TanStack Virtual 3.14.34** for the ordinary dense paginated operational table, paired with the semantic reading-list alternative and explicit platform-owned keyboard/ARIA acceptance. Keep **AG Grid Community 37.0.0** as a specialized alternative only where its built-in filtering and grid interactions justify its wider column footprint; avoid shipping both grid implementations without a measured requirement. Build a separate semantic report/evidence viewer for source spans, page continuation and locators; neither operational grid is evidence of that viewer's correctness. Keep graph and PDF/code viewers as conditional specialized components pending their own workflow evidence.

This recommendation reflects the matched screenshots, exact package/license checks, form integration and current project emphasis on compact bilingual workflows. It still carries material uncertainty: Mantine has no first-party operational grid; TanStack transfers keyboard, ARIA and screen-reader work to the platform; the 550-row dataset is synthetic and not a performance benchmark; AG Grid's Russian vendor strings need review; no candidate has verified WCAG 2.2 AA conformance here. The owner visual-direction and component selection are **pending**. No choice in this section is owner-approved, and G004 must remain gated.

### Verification limits

- `npm run build`: PASS; production output contains only the disabled showcase stub, not synthetic fixtures.
- `npm run test:config`: PASS (5/5).
- `python3 scripts/dev.py test-e2e`: PASS (2/2) in the managed isolated test slot. The first sandboxed attempt failed because `uv` could not write its cache; the authorized rerun outside that sandbox completed and cleaned up the isolated containers and fixed test processes.
- Browser checks confirmed TanStack artifact keyboard selection/focus retention, RU labels on job/model routes, model detail changes with row selection, report page/source reference changes, and simulated cancellation removing illegal follow-up commands.
- The Playwright browser reported `visualViewport.scale=1` after the browser-key shortcut attempt; no actual 200% zoom evidence was produced. Screen-reader testing, measured contrast across all themes, full keyboard journeys for each scenario, and assistive-technology conformance remain unverified. Do not treat screenshot evidence as a substitute.
- Updated UX and QA review files are under `docs/execution/reviews/G003/independent-ux-review.md` and `independent-qa-review.md`. The latest UX review status and QA follow-up must be reflected after their reports are finalized; earlier reports identified concrete defects that have since been corrected, so always use their latest revisions.
- `npm run build`: PASS on current source; emitted `ShowcaseDisabled` chunk is 40 bytes and contains no fixture bundle.
- `npm run test:config`: PASS, 5/5, including fixed-port and production showcase replacement checks.
- `python3 scripts/dev.py test-e2e`: PASS, 2/2; managed test containers and fixed test processes were cleaned up.
- Owner checkpoint is prepared, not owner-approved. No G004 production implementation or component selection begins from this packet. Full acceptance remains incomplete while actual 200% zoom and review-gated acceptance items are unresolved.
- The latest independent QA and UX reports are `docs/execution/reviews/G003/independent-qa-review.md` and `independent-ux-review.md`; both keep full acceptance blocked on zoom/accessibility/responsive evidence. The QA report reviewed the final mobile focus-reveal path using `live-browser-checks.md`; the UX report predates that small navigation adjustment, so its corresponding navigation finding should be read alongside the coordinator's later browser result. Actual 200% zoom and full accessibility coverage remain unresolved.
