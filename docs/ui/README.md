# Knowledge Workbench — static design specification

These original static boards define the candidate visual direction under ADR-0007 and [interaction specification](../09-UX.md). PNG previews and editable SVG sources describe the same design. No executable prototype, fake service, test route or synthetic production state is supplied. Inspect the boards as visual instructions, then build real functionality in the existing managed application. Owner acceptance is on the actual live application, not this gallery. Do not copy previous UI attempts.

## Design intent

A calm, compact professional workbench. Persistent shared chrome, clear labeled activity navigation, contextual explorer, resumable open work, task-owned main area, optional companion/inspector, and truthful status. No compulsory sidebar or inspector for every task. Search content is distinct from finding and opening an object. Open contexts retain their own scope; tabs do not confer access. Ordinary reading is simple, comparison is opt-in. The ultrawide board illustrates user-opened complementary work, not an automatic breakpoint that fills the screen. Administration is a real tool with resource-specific list/detail forms, not a document viewer.

## Implementation map

The owner column uses retained G/MS contract IDs. These identify technical responsibility, not activatable goals; follow [ordered stages](../12-ROADMAP.md). Apply the [frontend architecture](FRONTEND-ARCHITECTURE.md) to actual feature implementation.

The filename stem identifies both a PNG and an SVG in `boards/`. All visible names, content, counts and values are illustrative design data. Only actual authorized supported actions and data may be exposed. A future board is not a requirement to implement that feature early.

| Board (filename stem) | Design decision | Actual implementation owner |
|---|---|---|
| 01-setup-1440 | Owner-controlled bootstrap | G011, G009 policy |
| 02-sign-in-1440 | Simple authentication surface | G011 |
| 03-first-live-account-1440 | First authenticated account and real preferences, without fictional business destinations | G011 |
| 04-empty-library-1440 | Direct first collection action | G012/G013 |
| 04-catalog-1440 | Safe discovery and request access, without content leak | G013 |
| 05-library-1440 | Typed KU hierarchy, contextual list and optional inspector | MS1 after G012/G013 |
| 05-library-dark-1440 | Same structure in dark theme | MS1 |
| 05-knowledge-search-1440 | Scoped content search distinct from navigation/filtering | MS1/R06 |
| 06-collection-settings-1440 | Organizational metadata separate from policy and system state | G012/G013 |
| 06-ku-properties-1440 | Type contract and permitted metadata/defaults | MS1 KU owner |
| 07-create-ku-1440 | Registered supported type selection | MS1 KU owner |
| 08-applications-1440 | Discover actual compatible apps, select before entering | MS2 initially; later extension owners |
| 09-assistant-1440 | Scoped chat with input, answer and optional source companion | MS2/R15-A |
| 09-assistant-dark-1440 | Same agent composition in dark | MS2 |
| 09-assistant-3440 | Optional comparison and activity while retaining agent | MS2, later justified comparison |
| 10-document-import-1440 | Choose compatible importer, files and actual run parameters | MS1 |
| 11-relationships-dark-1440 | Bounded heterogeneous neighborhood, list alternative and edge evidence | MS1 explicit links; graphical and enrichment capabilities later |
| 12-dataset-1440 | Typed data reader and exact operation access | MS4/R03/R10 |
| 13-plugin-review-1920 | Independent non-chat application, evidence and review distinct from publication | MS3/MS4 and extension owners |
| 14-admin-users-1440 | Dense People management with selected user | G018 |
| 14-admin-invite-1440 | Real invitation creation and assignment | G018/G011 |
| 15-admin-endpoints-1440 | Actual endpoint resources, protocol/trust/credentials separate | G014, live verification G021 |
| 16-admin-models-1440 | Models, capability-specific settings, profiles and pools distinct | G014/G021 |
| 17-assistant-narrow-390 | Narrow task/companion switching without losing agent context | MS2 |

## Authority and limitations

See 09-UX for the property/authority model and proposed choices requiring confirmation at G009/G012/G013/MS1. Illustrative field values, defaults, role operations, policy switches and reader availability are not approved API/DDL or permissions. Do not expose unsupported actions, unverified model capabilities or real credentials in production. Each owning goal resolves its exact field contract, security, error states, EN/RU and accessibility. Standard readers and specialized plugins remain independent. Actual admin grants, jobs, publication, provider calls, evidence, current authorization and persistence require their existing technical gates. No advanced graph/analytics/plugin SDK prerequisites are added to the first real document agent.

Use the first three boards at G011; extend the same live application incrementally. Never implement all boards in advance. No separate visual goal or review of a mock is required.
