# Frontend architecture — real SPA workbench

Authority: [interaction design](../09-UX.md), [visual standard](../13-UI-STANDARD.md), [Workbench patterns](WORKBENCH-PATTERNS.md), [UI acceptance](../execution/UI-ACCEPTANCE.md), [boards](README.md) and [foundation](../../FOUNDATION.md). Implement the shared foundation in the real application with present consumers; extend it as later tasks justify. Do not prebuild future features.

## Stack and boundaries

Keep React, TypeScript, Vite/HMR, Mantine and FastAPI with the existing same-origin API proxy/fixed ports. Vite builds and serves the SPA; it does not own application interaction, state or authorization. No Next.js/SSR migration or extra frontend server. The current stack is a baseline, not a closed component catalogue. Select appropriate established components/libraries for actual workflows. Check compatible pinned versions, commercial-use licensing, maintenance, integration, keyboard/accessibility, theme and localization; record consequential choices and focused evidence. Prefer reuse over custom infrastructure, avoid redundant competing shared mechanisms. No blanket ban on additional dependencies or mandatory vendor for specialized views.

| Concern | Direction |
|---|---|
| Routing | React Router Data Mode; persistent authenticated layout, real deep links/history, route errors. |
| Server state | TanStack Query when real remote workflows justify it; one typed API layer/cache, not parallel loader/client caches. |
| API contract | S02.2 uses a small typed client for the existing identity endpoints, with safe errors and abortable reads. No public OpenAPI endpoint or generation infrastructure at this increment. Evaluate generation from the actual FastAPI contract when broader consumers justify it. |
| Local work state | React reducer/context initially; Zustand only for demonstrated cross-feature need. |
| Locale/theme | i18next/react-i18next and one semantic theme/token source bridged to Mantine and any additional component libraries; RU/EN and light/dark. |
| Layout | One shared region controller and compatible resizable panes; consider [react-resizable-panels](https://github.com/bvaughn/react-resizable-panels), [Dockview](https://dockview.dev/docs/overview/introduction/) Splitview/Gridview/Dockview or another suitable solution. Evaluate actual requirements, not feature count. |
| Feedback and controls | Existing Mantine or compatible notification, overlay, select, context-menu, icon and help components. Choose data-grid/tree/graph/viewer libraries as consumers arrive; no forced uniform widget. |
| Browser verification | Existing Playwright tooling; real API and isolated services; no fixture route reachable in production. |

Organize source by responsibility as consumers arrive: application bootstrap/providers/routing, workbench shell and context state, shared UI/API primitives, feature modules (identity, people, registry, library, activity, agents). Features use public shared interfaces, not arbitrary sibling internals. Core workbench routes to registered compatible feature contributions; it must not import each plugin-specific workflow as a fixed navigation or artifact category. Test actual capability availability and shared context/auth boundaries. Server authorization and policy never move into React. A plugin-owned view uses core context/API/feedback, theme and lifecycle; it can compose its own regions, panels and suitable components without shell knowledge of its domain. No arbitrary remote frontend code or speculative SDK. Do not expose a public extension ABI before actual independent plugin consumers prove it.

Select readers, property fields, available actions and task layouts through actual compatible registered contracts and server capabilities. A media extension, object label or domain never selects a hardcoded core workspace class. Source-specific controls and specialized plugin interactions remain within the relevant feature module. Shared navigation, authorization, context and evidence references remain type-aware without imposing a fixed corpus taxonomy.

## Persistent interaction model

Mount application providers and authenticated shell once for the signed-in session. Bootstrap/sign-in/invitation/recovery may use separate focused layouts. Preserve shell and unrelated open work while the active route changes. A workspace is a task instance, not a page or global collection variable. A supported URL identifies the current route/object; resolve it through current authorized server data. Routes do not confer access and are not the sole storage of session/work state.

Separate three ownership classes:

- **Server data:** identity, grants, collections, publications, jobs, agent sessions, model configuration. Fetch through the typed API; key caches by relevant actor/scope/identity and immutable revision as appropriate. Do not duplicate authoritative records in a workbench store. On confirmed mutation invalidate/refetch affected data; on sign-out/actor change/revocation purge affected protected queries, views and stale actions. Prevent late responses restoring inaccessible data. Server remains authoritative on every read/command/delivery.
- **Working UI state:** open task instances, activation, return origin, selected object/revision/representation/locator, per-task selection/filter/scroll, unsaved form input and optional companion/panel/focus state. Start with a small reducer when multiple real contexts exist; preserve state while switching. Do not silently change an agent scope when the active collection changes. Close versus cancel are distinct; unsaved work gets save/discard/stay. Do not persist confidential payloads or credentials to browser storage. Reload reconstructs only currently supported authorized contexts; durable agent/run state comes from server.
- **Preferences:** locale/theme and benign layout geometry/visibility keyed by non-sensitive layout kind; validated versioned local persistence with safe defaults/reset, no protected object IDs/titles, history, drafts, payloads, permissions or secrets. Account-specific server preferences only when supported. Never deserialize arbitrary third-party panel state into trusted routes or components.

Use one consistent API error pattern for unauthenticated, denied, unavailable, invalid, conflict and transient failures; show truthful state. Use approved cookie/session/CSRF/origin policy from identity contracts. No bearer secrets in client storage or VITE_* config. Durable SSE/replay enters with actual jobs: snapshot/cursor, reconnect/resnapshot, dedupe, current authorization and version-aware cache updates. No fake running state.

## Shared shell, regions and overlays

The shell owns persistent chrome, authorized activity navigation, region visibility/size/focus, layout preference validation and shared overlay/notification placement. A feature owns its task selection, data, draft, scroll and contextual commands. Use stable region/task identities: do not key a feature by panel width, visibility or focus mode. Hide may suspend expensive work without discarding authorized UI state; no hidden focusable controls. Unmount and purge on authority loss. Keep route/deep-link/back behavior consistent with selected detail; narrow and desktop presentations are the same task, not competing state.

Use full-viewport root, explicit height, min-width/min-height: 0 and independent scroll containers. Implement [Workbench patterns](WORKBENCH-PATTERNS.md) region controls now for actual explorer and Users detail. The user can collapse/restore, resize with pointer and keyboard, maximize/restore and reset layout. No body-level scroll or universal page max-width in authenticated shell; forms/readers can own bounded content. Prefer fixed chrome plus a shared split/region primitive; select the simplest suitable library. Feature-local specialized layout or viewer engines may coexist when they do not compete for ownership of shell geometry, shared task identity or authority. No requirement for drag-to-dock, arbitrary grids, detached browser windows or public plugin SDK in S03.1.

Use one overlay host or coordinated portals above clipped/transformed panels, with theme propagation, explicit stacking and focus management. Context commands resolve the clicked/keyboard-targeted object, not unrelated stale selection; check current authority on dispatch. Shared feedback distinguishes confirmed success, failure/unknown result, inline validation and ongoing state. Do not let toast, menu or dialog persistence leak protected content across actor/authority changes.

## Progressive delivery

- S02: accepted functional identity baseline (setup/login/account/registration/recovery/password change). Historical UI evidence stands; restyle real existing entry/account routes under S03.1 without changing accepted security behavior.
- S03.1: complete the shared compact visual/interaction foundation using actual Users and Account. First owner checkpoint on real Users list/detail and shell; then apply accepted patterns to all current screens and run [UI acceptance](../execution/UI-ACCEPTANCE.md). No new product API or future feature solely for a UI illustration.
- S03.2–S04: extend the same live shell and list/detail/settings patterns for Teams, Invitations and registry; add suitable specialized components as necessary.
- S05–S07: real job activity/status and real collection explorer as services become available.
- S08–S09: actual readers, typed data, evidence and search; add open-work contexts, splits/comparison, graph and large-data controls with actual consumers.
- S10–S11 and later: agent and specialized plugin workspaces, citation companions, independently scoped tasks, durable reconnect and close-versus-execution semantics. Layout contracts remain extensible; do not force chat, table or wizard.

Verify actual rendered interaction and the owning feature's security/failure behavior on the fixed managed preview; use the UI acceptance contract for applicable checks and evidence. Code and dependency changes belong to the owning implementation task.
