# Knowledge Workbench — static design specification

The boards are illustrative workflow/composition references under [interaction specification](../09-UX.md). D53 supersedes the older visual treatment and fixed geometry: follow [UI standard](../13-UI-STANDARD.md), [Workbench patterns](WORKBENCH-PATTERNS.md) and [UI acceptance](../execution/UI-ACCEPTANCE.md) first. The new S03.1 SVGs illustrate the compact direction; older SVG/PNG boards retain scenario/semantic value but are not pixel targets or permission/API contracts. No executable mock. Owner accepts the actual managed application, not this gallery. 

## Design intent

A calm, compact professional workbench. Persistent shared chrome, compact accessible activity icons, resizable/hideable explorer and contextual detail, resumable open work when supported, task-owned main area, optional companion/inspector, and truthful status. Overlay feedback and contextual commands preserve geometry and work. No compulsory sidebar or inspector for every task. Search content is distinct from finding and opening an object. Open contexts retain their own scope; tabs do not confer access. Ordinary reading is simple, comparison is opt-in. The ultrawide board illustrates user-opened complementary work, not an automatic breakpoint that fills the screen. Administration is a real tool with resource-specific list/detail forms, not a document viewer.

## Historical S03.1 reference

- [Users — compact list/detail, dark](boards/18-workbench-users-dark-1440.svg): real feature composition, resizable regions, contextual toolbar and target detail; illustrative example, not product data.
- [Account — compact settings, light](boards/18-workbench-account-light-1440.svg): labels and controls, meaningful help, non-reflow notification, shared chrome.

Both boards use the initial semantic palette and geometry defaults; resize/collapse evidence applies only to actual spatial workspaces. S04-R uses the [new visual standard](../13-UI-STANDARD.md) and [R0 rendered specimens](../execution/S04-R0-AUDIT.md#rendered-audit-and-design), not these boards, to review consequential new patterns. Do not copy sample rows or visible actions as implementation authority.

## Implementation map

The owner column identifies implementation stages. Follow the [ordered roadmap](../12-ROADMAP.md) and [frontend architecture](FRONTEND-ARCHITECTURE.md).

The filename stem identifies the SVG in `boards/`, and a PNG preview where present. All visible names, registered type labels, content, counts and values are illustrative design data. Example object titles and type options are neither a taxonomy nor predefined core classes; obtain actual registered types, compatible readers, actions and fields from server capabilities. A document-oriented application is one possible plugin, not a platform-wide model. Boards showing a named Document Assistant, an existing KU or a file list illustrate particular tasks; actual collection-level ingestion starts with capability selection, optional target and plugin-owned interaction. The first assistant may consume compatible typed data and relationships through the same access engine. Board example content does not limit actual features. Only actual authorized supported actions and data may be exposed. A future board is not a requirement to implement that feature early.

| Board (filename stem) | Design decision | Actual implementation owner |
|---|---|---|
| 01-setup-1440 | Owner-controlled bootstrap | S02, identity/authorization policy |
| 02-sign-in-1440 | Simple authentication surface | S02 |
| 03-first-live-account-1440 | First authenticated account and real preferences, without fictional business destinations | S02.2 read-only account/preferences; S02.3 password change; S03.1 profile editing |
| 04-empty-library-1440 | Direct first collection action | S07.9–10/S07.11–12 |
| 04-catalog-1440 | Safe discovery and request access, without content leak | S07.11–12 |
| 05-library-1440 | Typed KU hierarchy, contextual list and optional inspector | S08/S09 |
| 05-library-dark-1440 | Same structure in dark theme | MS1 |
| 05-knowledge-search-1440 | Scoped content search distinct from navigation/filtering | MS1/R06 |
| 06-collection-settings-1440 | Organizational metadata separate from policy and system state | S07.9–10/S07.11–12 |
| 06-ku-properties-1440 | Type contract and permitted metadata/defaults | S08.2 |
| 07-create-ku-1440 | Optional registered grouping selection; not an ingestion prerequisite | S08.2–3 |
| 08-applications-1440 | Discover actual compatible apps, select before entering | MS2 initially; later extension owners |
| 09-assistant-1440 | Scoped chat with input, answer and optional source companion | MS2/R15-A |
| 09-assistant-dark-1440 | Same agent composition in dark | MS2 |
| 09-assistant-3440 | Optional comparison and activity while retaining agent | MS2, later justified comparison |
| 10-document-import-1440 | Select actual ingestion capability first, optional target and capability-specific settings; no manual KU prerequisite | S08.7, extend S09.8 |
| 11-relationships-dark-1440 | Bounded heterogeneous neighborhood, list alternative and edge evidence | S09 graph and evidence; S12 enrichment |
| 12-dataset-1440 | Typed data reader and limited exact operation access | S09.5–6; extend S12/S13 |
| 13-plugin-review-1920 | Independent non-chat enrichment/review application; evidence distinct from publication | S09.7; extend S12/S13 |
| 14-admin-users-1440 | Dense People management with selected user | S03 |
| 14-admin-invite-1440 | Real invitation creation and assignment | S03/S02 |
| 15-admin-endpoints-1440 | Actual endpoint resources, protocol/trust/credentials separate | Historical S04; reworked by S04-R |
| 16-admin-models-1440 | Models, operation bindings and endpoint relationships, capability-specific settings, profiles and pools distinct (boards illustrative; S04-R runtime contract governs) | S04/S06.2 |
| 17-assistant-narrow-390 | Narrow task/companion switching without losing agent context | MS2 |

## Authority and limitations

See 09-UX for the property/authority model and proposed choices requiring confirmation at identity/authorization policy/S07.9–10/S07.11–12/MS1. Illustrative field values, defaults, role operations, policy switches and reader availability are not approved API/DDL or permissions. Do not expose unsupported actions, unverified model capabilities or real credentials in production. Each implementing task resolves its exact field contract, security, error states, EN/RU and accessibility. Standard readers and specialized plugins remain independent. Actual admin grants, jobs, publication, provider calls, evidence, current authorization and persistence require their existing technical gates. Complete initial graph and retrieval capabilities before the first agent; full advanced analytics and public plugin SDK follow their owning stages.

Boards 01–03 describe the S02 workflows; from the S03.1 correction onward use the updated visual/interaction contract and new reference boards. Extend the same live application incrementally; never implement all boards in advance or accept a mock.
