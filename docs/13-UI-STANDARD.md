# Production visual and interaction standard

Use [09-UX](09-UX.md), the [new static design boards](ui/README.md) and [ADR-0007](../decisions/ADR-0007-LIVE-APPLICATION-DELIVERY.md). The boards specify the visual target; owner approval occurs against the **actual running application**. Do not derive design from retired UI, reproduce a synthetic app, or create a separate design/demo server. Existing licensed React/Mantine primitives may be used for implementation, not as visual design decisions. Use pinned compatible versions; verify dependencies and commercial-use licenses for actual components. No new library survey or blanket wrapper framework.

The [frontend architecture](ui/FRONTEND-ARCHITECTURE.md) defines implementation boundaries for the persistent SPA; the [ordered roadmap](12-ROADMAP.md) governs feature sequence. Old G IDs denote retained technical scope only.

## Visual system

Professional, compact, desktop-first, familiar to a non-programmer. One flat coherent surface with clear region separators and deliberate hierarchy. White/dark working area, slightly differentiated explorer/chrome, restrained active accents. Tables, toolbars, forms and inspectors are operational tools, not dashboard cards. Avoid gratuitous gradients, glass, huge headings, oversized gutters, decorative badges, redundant icons, nested cards, empty panels or ornamental charts. Do not show raw internal identifiers as ordinary navigation. Use actual affordances, labels and content rather than page descriptions explaining what a missing feature might do.

| Token | Light | Dark |
|---|---|---|
| Canvas | #F5F7FA | #151B24 |
| Primary surface | #FFFFFF | #1C2430 |
| Chrome | #EEF2F6 | #212B38 |
| Explorer | #F0F3F7 | #1B2531 |
| Activity rail | #E5EBF2 | #17212C |
| Divider | #D3DCE7 | #38495D |
| Text | #182334 | #E9EFF6 |
| Muted text | #536479 | #ACBBCB |
| Action/link | #2459A6 | #8AB4F8 |
| Filled primary button | #2459A6 | #3973C5 |
| Selection | #E1EBFA | #2D486A |
| Success text | #237455 | #7DD3AB |
| Warning text | #94621B | #EAC27B |
| Error text | #B23B40 | #F29CA4 |

Use semantic tokens for focus, disabled, hover, statuses and surfaces; test actual contrast combinations, not just hex values. Warning/error/hypothesis always text plus icon/line encoding; color alone is not meaning. Board font is Inter (locally licensed if adopted) or a comparable Cyrillic-capable sans; no network font dependency. Use monospace for code and tabular digits for numeric columns. Body 13–14 px, muted metadata 11.5–12.5 px, task title 20–22 px, section 14–16 px. Main text line-height 1.45–1.6. Maintain readable text at zoom, not shrink it to fit. Spacing 4/8/12/16/20/24/32 px. Routine control 32–36 px, forms 36–40 px, table row 34–42 px or 44–58 px for two-line rows. Radius 4–6 px, 8 px dialog/composer. Shadows only overlays. Icons consistent 16–20 px, labeled/tooltip and accessible names. Min target 24 CSS px or WCAG spacing exception; prefer 44 px on touch.

## Shared desktop composition

At 1440 × 900: top bar 46 px, labeled activity rail ~68 px, explorer ~246 px (user-adjustable/collapsible when justified), open-work strip 36 px, status 26 px, task canvas flexible, typical inspector ~300–360 px. These are starting dimensions from the boards, not a fixed global grid. Task-owned layout controls actual region sizes. Use semantic state and shared CSS tokens, no separate hardcoded theme implementations. When only one real tool is available, omit unnecessary regions. Do not show inaccessible or unsupported tools as permanent placeholders. Compact task headers with scope, actions adjacent to affected content, no duplicated giant page titles and toolbar buttons. Open-work overflow for many contexts; meaningful active indication and close/focus behavior. A user may claim more room for the main task without losing it.

On normal desktop keep working regions independently scrollable where useful; sticky grid header and bottom composer, bounded readable text and forms. Optional inspector/companion closes or resizes with appropriate minimum size. Extra width is **user-chosen useful working capacity**, not automatic columns, widened forms or giant empty cards. At 3440×1440, the agent comparison board illustrates independently opened readers and optional jobs drawer. Admin forms remain bounded beside their selected record; do not fill all width unnecessarily. At narrow widths hide/collapse explorer and present a single active surface or accessible overlay for evidence; maintain return/focus and status. No horizontal scroll of entire application; wide data/report/code canvases own scrolling. Do not claim full desktop parity for complex graph/table editing on mobile.

## Reusable interaction patterns

- Table/list: semantic heading, one filter/search toolbar, selection and contextual details, sortable/filterable/paginated where supported, visible counts scoped to actual results, sticky header, aligned numeric precision/units. No fake counts or inactive sample rows. A current publication and pending replacement are separate states.
- Tree/explorer: meaningful type icons, labels, explicit expansion, keyboard focus, accessible selection, filter, long-name tooltip. Collections/KUs/folders retain distinct semantics. Don't render thousands of artifacts in navigation.
- Forms: clear labels, helpful `?` or inline guidance for unfamiliar controls, validation near field and useful summary, field dependencies and progressive advanced settings; save/discard/stay for unsaved changes; preserve authorized edits after recoverable failure. Actual server-derived legal actions and mutation consequences. Write-only secret replacement, no secret echo.
- Menus/dialogs: primary action explicit, secondary contextual; destructive actions separate with consequence/confirmation, no generic all-purpose settings panel. Keyboard focus trap/return for modal, Escape where safe, accessible name. No duplicate controls merely to fill a toolbar.
- Feedback: loading/empty/ready/unauthorized/missing/stale/offline/degraded/error/partial as applicable. Pending command is not confirmed action. Plain-language reason and recovery, optional technical detail. Shared notifications do not replace persistent actionable state. Never invent completion, capacity, coverage or connectivity.
- Readers and specialized applications: follow shared shell/tokens/policy, not compulsory uniform layout. Match 09's reader identity, evidence, graph/list, data and report patterns. Source-faithful layout/interpretation/exact operations separate. User-owned working results separate from published knowledge.

## Actual UI acceptance, not prototype acceptance

WCAG 2.2 AA target: normal text 4.5:1, large 3:1, relevant non-text controls 3:1; semantic HTML, keyboard/focus, accessible labels/help, reduced motion and meaningful live announcements. EN/RU fully translated for exposed functionality, dates/numbers localized; include long Cyrillic labels. Automated checks supplement actual keyboard/browser review.

For every UI increment: (1) read relevant board and real API/state contract, briefly resolve only material contradictions; (2) implement real workflow on managed application at the owner URL; (3) inspect actual rendered result, both themes, relevant EN/RU, normal and narrow sizes, actual 200% zoom where applicable; (4) for consequential shared composition compare 1440×900, 1920×1080, 2560×1440, 3440×1440 and representative 1280×800 / 1024×768 / 768×1024 / 390×844; (5) obtain owner feedback on live UI before expanding/reusing consequential patterns; (6) independent UX reviewer inspects actual interaction and screenshots, independent engineering reviewer checks service, security and failure behavior. Fix material findings, record exact commands, role, viewport, evidence and PASS/FAIL/BLOCKED/NOT RUN. Do not require exhaustive viewport matrix for a local change unrelated to layout. Owner aesthetic/product decision and technical PASS are separate.

Never create a mock route, simulated login, fictitious job, client-side registry, standalone prototype or demo app. Isolated unit/integration test fixtures and deterministic provider doubles remain appropriate for technical negative tests; seed test records only through actual supported test/service paths and never misrepresent them as live product functionality. No private data/secrets in screenshots, Git or browser bundles. No test-only components reachable in production. No acceptance based on static board rendering.

Use [17-DEV-ENVIRONMENT](17-DEV-ENVIRONMENT.md): same managed owner preview, fixed 5173/8080, isolated 5174/8081 tests, ownership verification and HMR. Keep the actual preview running. Initial UI review is the real G011 identity/account/workbench flow, not a health screen. Each later feature expands that application, using the current accepted live shell and this design specification. No separate design/foundation goal before useful work.
