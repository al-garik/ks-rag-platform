# Frontend architecture — real SPA workbench

Authority: [interaction design](../09-UX.md), [visual standard](../13-UI-STANDARD.md), [boards](README.md), [foundation](../../FOUNDATION.md). This is an implementation direction for the actual feature increments, not an additional UI goal. The following conventions apply to the accepted stack. Do not implement all future mechanisms or dependencies now.

## Stack and boundaries

Keep React, TypeScript, Vite/HMR, Mantine and FastAPI with the existing same-origin API proxy/fixed ports. Vite builds and serves the SPA; it does not own application interaction, state or authorization. No Next.js/SSR migration or extra frontend server. Adopt these established candidates at their first real consumer after checking pinned compatible versions, commercial-use licenses and focused integration; record choices, not a new general library survey.

| Concern | Direction |
|---|---|
| Routing | React Router Data Mode; persistent authenticated layout, real deep links/history, route errors. |
| Server state | TanStack Query when real remote workflows justify it; one typed API layer/cache, not parallel loader/client caches. |
| API contract | S02.2 uses a small typed client for the existing identity endpoints, with safe errors and abortable reads. No public OpenAPI endpoint or generation infrastructure at this increment. Evaluate generation from the actual FastAPI contract when broader consumers justify it. |
| Local work state | React reducer/context initially; Zustand only for demonstrated cross-feature need. |
| Locale/theme | i18next/react-i18next and Mantine theme/tokens at real identity UI; RU/EN and light/dark. |
| Browser verification | Existing Playwright tooling; real API and isolated services; no fixture route reachable in production. |

Organize source by responsibility as consumers arrive: application bootstrap/providers/routing, workbench shell and context state, shared UI/API primitives, feature modules (identity, people, registry, library, activity, agents). Features use public shared interfaces, not arbitrary sibling internals. Core workbench routes to registered compatible feature contributions; it must not import each plugin-specific workflow as a fixed navigation or artifact category. Test actual capability availability and shared context/auth boundaries. Server authorization and policy never move into React. A plugin-owned view uses core context/API/feedback and shared tokens but defines its own task layout; no arbitrary remote frontend code or speculative SDK.

Select readers, property fields, available actions and task layouts through actual compatible registered contracts and server capabilities. A media extension, object label or domain never selects a hardcoded core workspace class. Source-specific controls and specialized plugin interactions remain within the relevant feature module. Shared navigation, authorization, context and evidence references remain type-aware without imposing a fixed corpus taxonomy.

## Persistent interaction model

Mount application providers and authenticated shell once for the signed-in session. Bootstrap/sign-in/invitation/recovery may use separate focused layouts. Preserve shell and unrelated open work while the active route changes. A workspace is a task instance, not a page or global collection variable. A supported URL identifies the current route/object; resolve it through current authorized server data. Routes do not confer access and are not the sole storage of session/work state.

Separate three ownership classes:

- **Server data:** identity, grants, collections, publications, jobs, agent sessions, model configuration. Fetch through the typed API; key caches by relevant actor/scope/identity and immutable revision as appropriate. Do not duplicate authoritative records in a workbench store. On confirmed mutation invalidate/refetch affected data; on sign-out/actor change/revocation purge affected protected queries, views and stale actions. Prevent late responses restoring inaccessible data. Server remains authoritative on every read/command/delivery.
- **Working UI state:** open task instances, activation, return origin, selected object/revision/representation/locator, per-task selection/filter/scroll, unsaved form input and optional companion/panel/focus state. Start with a small reducer when multiple real contexts exist; preserve state while switching. Do not silently change an agent scope when the active collection changes. Close versus cancel are distinct; unsaved work gets save/discard/stay. Do not persist confidential payloads or credentials to browser storage. Reload reconstructs only currently supported authorized contexts; durable agent/run state comes from server.
- **Preferences:** locale/theme and benign layout preferences; local persistence initially where appropriate, no authorization or sensitive object history in it. Account-specific server preferences only when supported.

Use one consistent API error pattern for unauthenticated, denied, unavailable, invalid, conflict and transient failures; show truthful state. Use approved cookie/session/CSRF/origin policy from identity contracts. No bearer secrets in client storage or VITE_* config. Durable SSE/replay enters with actual jobs: snapshot/cursor, reconnect/resnapshot, dedupe, current authorization and version-aware cache updates. No fake running state.

## Layout and progressive delivery

Use full-viewport application root with explicit height, flex/grid, `min-width: 0` / `min-height: 0` where needed, and independent scrolling in work areas. Scope health styles to health only; no global centered page, max-width wrapper or body-level scrolling for desktop workbench. Keep compact chrome/status, labeled activity navigation, task-owned main workspace and optional contextual explorer/companion/activity regions. Panel resize/collapse/focus where justified by real task; additional width is useful optional work, not stretched forms. Narrow mode uses accessible single task/overlay with return focus. No generalized docking engine.

- S02: actual secure bootstrap/login/account, persistent authenticated layout, shared theme/locale/API and basic navigation for available features only. Verify at the fixed live preview; no imaginary Library/Apps or empty panel placeholders. Owner accepts before replication.
- S03–S04: real admin list/detail/forms, shared error/help/confirm primitives and context-preserving navigation. S06 adds real registry verification; S07 adds Activity from real lifecycle producers. Add actual modules only.
- S07–S09: actual library explorer, typed objects, open-work handling with real readers and search, evidence/relationships; actual panel/companion behavior with real consumers.
- S10–S11: agent run/session integration, citation reader companion while preserving the conversation; verify independent scopes, revocation, reconnect and close-versus-execution.

Review actual rendered workflows with the owner and independent UX reviewer; check both themes, RU/EN, normal/ultrawide/narrow, keyboard/focus and negative states as relevant to the change. Follow doc 13; no test of static boards substitutes for acceptance. Keep existing preview and backend authoritative. Implementation code and dependency locks are changed only by the owning task.
