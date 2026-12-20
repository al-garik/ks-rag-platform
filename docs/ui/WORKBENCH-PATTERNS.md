# Workbench spatial and interaction contract

**S04-R correction:** regions below are optional composition patterns, not required chrome. Standard pages, master-detail, editor, dashboard and focused workspaces are equally valid. No empty panels or forced activity rail/explorer/status console. Use the [new visual standard](../13-UI-STANDARD.md) and [recovery plan](../execution/S04-R-RECOVERY-PLAN.md); R0 reconciles older conflicting rules.

Normative behavior under D53; [visual defaults](../13-UI-STANDARD.md), [technical ownership](FRONTEND-ARCHITECTURE.md), [acceptance](../execution/UI-ACCEPTANCE.md). Inspired by [VS Code workbench](https://code.visualstudio.com/docs/editing/getting-started/userinterface) and [custom layout](https://code.visualstudio.com/docs/configure/custom-layout), not its file/code model. The purpose is to let people arrange useful work, not to imitate an IDE mechanically.

## Regions and ownership

| Region | Purpose |
|---|---|
| Title bar | App identity, visible layout controls, account menu; global find/open and notification access when real. |
| Activity rail | Switch available top-level tools; selecting the active tool can toggle its explorer. Account/Admin now; future tools only when implemented and authorized. |
| Primary sidebar / explorer | Tool-local navigation, hierarchy, scope picker or work list. Not a duplicate of the activity rail, content search or full data table. |
| Workspace | Primary task; may contain settings, data, graph, reader, editor, wizard, chat or specialized composition. Owns task toolbar and scroll. |
| Open-work strip / editor groups | When multiple meaningful contexts exist, named closable work with overflow and optionally split comparison. Not compulsory tabs on every settings form. |
| Secondary sidebar / companion | Contextual detail, properties, evidence or a second task. Visible only with actual content; can be hidden and restored independently. |
| Bottom panel | Actual task output, review, activity/jobs or diagnostic tools, not a permanent empty region. |
| Status bar | Compact confirmed state and relevant available controls, not a second toolbar or claim of continuous health. |
| Overlay layer | Context menus, popovers, dialogs, tooltips and notifications above regions; independent of panel clipping. |

Shell owns its chrome and navigation regions; the task owns its meaningful composition and companion geometry. A pane may contain multiple views when beneficial; no forced permanent left/right/bottom layout or compulsory inspector. A feature can use a region, internal split or custom arrangement; it need not register a global activity for every view.

## User control and continuity

- On desktop every displayed primary/secondary/bottom panel intended as a persistent workspace region is resizable by pointer and keyboard, hideable and restorable through visible controls (and active-rail toggle for explorer). Use minimum usable sizes, a usable separator hit area and reset to defaults. A collapsed region gives space back to the workspace; no invisible width reservation or dead separator.
- S03.1 must implement these behaviors for the explorer and real Users list/detail split. Add a focus/maximize mode for the workspace with explicit restore of preceding layout. No need to show a bottom panel, editor tabs or unsupported future tools now.
- Show a meaningful panel header and close/collapse/restore affordance; selection of a user opens/updates detail beside the list, retains filters/paging and selection. Hiding detail retains its authorized selected target in memory and returns focus to the list; restoring revalidates current data. Explicitly closing/deselecting a target may clear its task state after any required dirty-work confirmation. Do not persist the target ID as geometry. No forced navigation away to perform short related operations.
- Resize, collapse, focus mode, responsive reflow and switching an open task must not reset selection, filters, scroll or authorized unsaved input. If leaving/closing would discard dirty input, show explicit save/discard/stay (or discard/stay when save is unsafe/unavailable); busy/unknown result has an honest resolution. Closing a UI pane is not job cancellation.
- Store only validated benign geometry/visibility locally, per layout kind, with version/fallback/reset; never save protected titles, IDs, queries, credentials or draft content as layout. Restore geometry after reload, clamp to current viewport; focus/maximize is temporary and does not overwrite preceding layout. Invalid or obsolete preferences cannot hide all navigation. No promise to reopen arbitrary documents or persist sensitive task content.
- Independent scroll: header/toolbar and status remain accessible; tables own wide scrolling and sticky headers; readers/graphs retain appropriate zoom/scroll. No desktop body scroll or whole-app horizontal scroll. At insufficient width collapse/overlay navigation and switch to a single list/detail surface with explicit back/return focus; keep controls reachable at 200% zoom. Restore user's desktop geometry when space returns. Don't make narrow presentation a second implementation.
- Layout and authority are independent: permission loss, actor change or sign-out purges protected data, open tasks, drafts, cached menus/overlays and pending responses as required by the security contract. Hidden is not revoked. Closing a panel is not revocation. A layout preference never grants access.

## Recommended compositions, not a closed catalogue

| Pattern | Useful for | Key rule |
|---|---|---|
| Focused entry | Setup, sign-in, invite/recovery | Small uncluttered focused form; same theme/controls; no authenticated shell or invented actions. |
| Settings | Account, Security, Preferences, collection/model options | Compact sections with labels and controls near one another; appropriate inline or stacked forms; save/discard and help local to changes. |
| List–detail | Users, Teams, Endpoints, Models, Profiles | Search/filter toolbar, dense list/table and selected-record detail independently adjustable; contextual actions and audit near target. |
| Explorer–workspace–inspector | Library, KUs, graph exploration, typed objects | Navigation is not content; selection opens appropriate compatible reader/tool; inspector supplemental. |
| Reader / comparison | Source, structured/derived view, evidence, data/report | Independent open contexts and scroll; align/sync only when meaningful, preserve precise provenance and distinguish interpretations. |
| Specialized tool | Agent, ingestion/enrichment, analytics, human review | Plugin chooses useful composition (including custom layout, form, wizard, chart, graph, conversation or canvas); shared chrome/context/help/feedback and current authority, not a universal chat or form. |

Pick a suitable pattern or extend/combine them. Do not force a component into a pattern where it harms the task. Future use of tabs/docking/drag-drop/detached views is an actual-consumer decision; do not create speculative workspace persistence or plugin ABI. Drag-drop, where used, needs valid semantic operation, keyboard/menu equivalent, preview/confirmation where consequential and honest server outcome.

## Commands, help and feedback

| Mechanism | Required behavior when applicable |
|---|---|
| Context menu | Right-click on meaningful objects (row/tree/item/tab/canvas entity), scoped to target, with equivalent discoverable button/menu and keyboard context-menu/Shift+F10. Do not intercept ordinary text selection or the browser's entire context menu. Show supported actions only; explain temporary disabled actions where useful. Clamp menus to viewport, close on Escape/outside, restore focus; no duplicate command implementations. |
| Popover / popup | Short contextual selection, help, quick properties or bounded edits without leaving work; accessible trigger, keyboard navigation, anchor/fallback placement, close/return focus. Use non-modal dialogs for independent auxiliary work if needed; modal only when attention/confirmation is actually required. No detached browser window requirement. |
| Confirmation / reauthentication | Modal with named target, actual consequences, safe cancel/default focus; explicit confirmation, no action on mere open. Existing authorization/freshness flow remains binding. Portal above resized/clipped panes, trap/return focus, prevent duplicate submissions. |
| Tooltip / help ? | Icon-only controls, truncated labels and non-obvious choices need understandable accessible text; tooltip on hover AND keyboard focus, touch-accessible alternative. Use a focusable ? popover for substantive parameter meaning, units, defaults, impact and examples if needed. Don't repeat obvious labels or use tooltip as sole essential validation/instruction. |
| Toast | Shared non-blocking lower-right stack above status bar; no layout shift, bounded count and unobtrusive dismiss/timeout for routine success, live announcement, no stolen focus. Show success only after confirmed commit. Uncertain outcome must say not confirmed and offer reconciliation. Actionable/persistent failure needs durable contextual state; avoid duplicate notifications. |
| Field / region feedback | Inline field validation, concise recoverable error and retained authorized edits; persistent empty/denied/offline/degraded/stale state where affected. No global interruption for local errors. Pending state prevents duplicate mutation. Actual durable activity remains available through its owning service when delivered. |

Frequently used commands belong near affected content; use contextual toolbars and overflow instead of duplicating actions in multiple unrelated locations. Menus, keyboard shortcuts and future command palette share the same command semantics and current-authority checks. A command also has an explicit pending/failed/confirmed outcome owned by its initiating context; navigation does not turn a pending mutation into success. Do not override browser/assistive shortcuts globally. Use semantic widgets and visible focus; status and help are localized. Use safe feedback text, never raw API bodies or secrets.

## Delivery order

S03.1: shared shell/region controls, compact theme/controls, overlay/help/feedback patterns with actual Users and Account as consumers. First approve real Users list/detail before replication; then migrate all currently exposed identity/profile/admin routes. Real Users row context menu, profile help and confirmed-save toast demonstrate the contract. No future destinations, fake content, unrelated backend changes or prototype.

S03.2–S04 extend the accepted system for actual admin resources. S05–S07 add real activity and collection navigation; S08–S09 add real open-work/readers/splits and specialized data/graph views; S10 onward adds agent/application contexts with independent scopes. New capabilities may introduce new layouts/components without invalidating the shared interaction model.
