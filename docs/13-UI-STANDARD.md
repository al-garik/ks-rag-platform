# Production visual and interaction standard

This is the visual contract for the real Workbench. [UX](09-UX.md) defines workflows; [Workbench patterns](ui/WORKBENCH-PATTERNS.md) defines region and interaction behavior; [frontend architecture](ui/FRONTEND-ARCHITECTURE.md) defines implementation; [UI acceptance](execution/UI-ACCEPTANCE.md) defines evidence. [Boards](ui/README.md) illustrate these rules, not a fixed set of permitted screens.

## Visual language

A compact desktop knowledge instrument, not a website/dashboard or a clone of VS Code. Continuous working surfaces, subtle region separation, restrained accents, clear selected/active/focused states and contextual commands. Favor information hierarchy over decorative cards, oversized headings, nested borders, giant gutters, uniform full-width forms and repeated introductory paragraphs. Preserve readable spacing and intentional quiet space; density is not miniaturization. Make the actual user task prominent.

Use one semantic token system, mapped into every component library. Establish these initial light/dark palettes in the real Users checkpoint; owner may refine them centrally before replication. No screen-local palette, unrelated accent or unthemed widget.

| Semantic role | Light | Dark |
|---|---|---|
| Workspace | #FFFFFF | #181A20 |
| Sidebar / rail | #F3F4F6 | #20232A |
| Chrome | #E9ECF0 | #252930 |
| Raised / overlay | #FFFFFF | #292D36 |
| Subtle separator | #D6DAE1 | #3C424D |
| Text | #242A33 | #E1E5ED |
| Muted text | #596575 | #A6B0BE |
| Accent / link / focus | #245EA8 | #83B2F0 |
| Selection surface | #E1EBF9 | #293D56 |
| Selection text | #204D88 | #D9E8FC |
| Hover | #E9EDF3 | #2B3039 |
| Filled primary / text | #245EA8 / #FFFFFF | #82B1EE / #17212D |
| Success text | #28714D | #8BD4A8 |
| Warning text | #94621B | #E1B87A |
| Error text | #A33136 | #F29CA4 |

Define remaining semantic tokens (control borders, disabled, danger, backgrounds, focus ring, overlay backdrop, shadow, icon and status variants) centrally. Subtle separators are not necessarily control boundaries; check actual combinations for contrast. Do not rely on color alone. Use a locally available, Cyrillic-capable sans (Inter or comparable); monospace for technical content and tabular digits where useful. Use one coherent icon family; exceptions for meaningful domain symbols, not decorative mixtures.

## Compact desktop defaults (CSS px at 100% zoom)

These are shared defaults by role, not a limit on all component sizes. Larger/specialized components, touch, accessibility, content and narrow modes may depart where needed. Keep shared tokens and justify deviations from the interaction/density system, not every content-specific dimension.

| Element | Default |
|---|---:|
| Title bar / status bar | 34 / 22 |
| Icon activity rail / icon | 46 / 22 |
| Explorer width (min–max) | 200 (160–400) |
| Inspector width (min–max) | 320 (240–600) |
| Users selected-record detail (min–max) | 360 (280–600) |
| Tabs / panel toolbar | 30 / 30 |
| Routine button, filter, select | 28 |
| Editable form input | 30 |
| Icon button | 26 × 26 |
| Tree / ordinary table row | 24 / 28 |
| Two-line table row | 40 |
| Main text / metadata | 13 / 12 |
| Workspace / section / panel title | 16 / 14 / 12 |
| Spacing scale | 4, 8, 12, 16, 24, 32 |
| Control radius / dialog radius | 4 / 8 |

Use normal readable line heights (about 1.4–1.5 for prose); controls may use tighter centered line-height. Desktop rail is icon-first with accessible names and tooltips; optional labels must not force a wide permanent rail. Prefer a single compact task header/toolbar, contextual inspector headers and small status indicators. Keep long text/forms readable rather than stretching with the viewport. Dense tables exploit usable width; numeric units/precision align. Reserve space for changing status when needed.

## Task width and visual consistency

A resizable workspace is not an instruction to stretch every task across it. Bound compact settings, short registries and sparse tables to a readable width; align the header, list, empty state and list-level actions on the same content edges. Keep row actions close to their records. Leave extra workspace quiet rather than pushing a few fields or commands to opposite sides of a wide pane. At narrow sizes, use the available width inside normal gutters and reflow without hiding essential actions or labels. Wide tables, comparison views and canvases may use more space when additional width exposes useful information or helps the task; explain why.

Compare the rendered task with an accepted adjacent workflow of the same kind. Check hierarchy and alignment, control sizes and spacing, where related actions and help appear, and what users see when a row is selected, a field is invalid, an operation is pending, or a result is confirmed. Reuse shared patterns where they help users predict what happens next; consistency is not identical widths or pixel matching. See [visual comparison evidence](execution/UI-ACCEPTANCE.md#rendered-consistency-check).

## Components and states

Reuse actual shared primitives for ordinary controls, overlays, focus, feedback and forms. New widgets or libraries are welcome when they better serve the task. Theme them through the same tokens, do not force everything into one generic form/table. Default desktop selects and menus use themed in-app overlays; native controls may be appropriate on mobile or for a documented accessibility/behavior reason. Do not blanket-restyle native content readers where fidelity matters.

One clear visible keyboard focus indication (typically 2 px accent, not stacked outlines); hover/active/disabled must not change geometry. Do not remove focus for keyboard users. Use accessible hit areas even for narrow visual separators, consistent alignment, and pointer/keyboard/touch equivalents. Distinguish selected object, active pane and focus. Use restrained motion and respect reduced motion.

Use compact labels, progressive help, clear field errors and stable save/discard affordances. Help icons and tooltips follow [interaction patterns](ui/WORKBENCH-PATTERNS.md#commands-help-and-feedback). Use actual allowed actions; no duplicate buttons to fill a toolbar. Toasts are non-layout-changing, not inline success banners. Use persistent inline state for validation or a condition requiring action, not transient toast alone. Scope technical details to explicit reveal; don't display sensitive diagnostics.

## Accessibility and evidence

WCAG 2.2 AA target: ordinary text contrast 4.5:1, large 3:1, relevant non-text controls 3:1; minimum targets 24 CSS px or applicable spacing exception, prefer 44 px on touch. Semantic HTML, keyboard/focus, accessible labels/help, meaningful live announcements, reduced motion. EN/RU fully translated for exposed functionality, including overlays, keyboard hints and long Cyrillic text. Respect zoom and localization rather than shrinking text. The [UI acceptance contract](execution/UI-ACCEPTANCE.md) owns actual rendered checks, applicability and owner approval.

One managed preview and real authorized flows; no static board, mock route, separate demo or automated screenshot alone establishes UI acceptance.
