# Corrected B1 execution evidence

> Historical G003 evidence: owner authorized early research closure. This record describes the archived showcase, not an approved production UI baseline. See [current closure](CLOSURE.md).

## Owner review checkpoint — final verification

The owner explicitly deferred remaining mock-only edge-case checks, including independent confirmation of exact job-origin scroll restoration, to keep G003 proportionate. The role/history disclosure was independently rechecked and passed before the final scroll adjustment; that adjustment was browser-checked by its worker before the last minor edit but not independently re-reviewed. On the final tree, `npm run test:demo` passed 165/165, `npm run test:config` passed 9/9, `npm run build` passed, `python3 scripts/dev.py test-e2e` passed 2/2 HTTP smoke checks, `git diff --check` passed, and the production bundle contained none of the checked synthetic markers. These are mock and environment checks, not production security or parser validation. Independent rendered UX review and graph engineering review, including the earlier failures and targeted corrections, are recorded in the corresponding review files. Owner visual acceptance remains pending.

## Starting checkpoint, 2026-12-12

- Owner approved the corrected B1 direction and implementation, prioritizing an early owner-visible library journey and proportionate mock behavior. Rendered UX and final B1 acceptance remain separate decisions.
- Branch: `research/g003-awaiting-product-ux`; archival base: `4955e96a86fff9c65660e74e672bcf6fbf111e58`; working tree clean at start. The rejected implementation and prior reviews remain in that commit.
- Existing preview: `http://192.168.1.12:5173/showcase/collections`. Listener PID 1063766 was verified as this checkout's Vite process, bound to port 5173; local HTTP returned 200. It initially serves the rejected prototype.
- Review of archived work: retain the shell, theme/localization foundations and focused mobile drawer where suitable; reassess context and route guards against new identities. Replace static KU labels, the small source-card model, repeated generic contextual actions and development probes in product discovery. Prior targeted passing reviews do not establish acceptance of corrected B1.
- Private corpus: bounded local inventory found a populated directory with multiple formats; no private names or content were used in fixtures. Both corpus directories are ignored and have no tracked paths. Format-specific real-corpus viewer validation remains NOT RUN; synthetic UI is not evidence of parser behavior.

## Pre-implementation UX input

Independent Terra UX input recommends separate navigable collection, KU and artifact pages: permitted collection details and openable typed KUs; a dense, searchable and paged KU list; a full artifact workspace with prepared source and representation views; and return preserving list state and position. At narrow widths, show one focused surface at a time and retain the established vertical drawer and reflowing header. Safe discovery, denied access, empty and filtered-empty, unavailable representations and missing evidence must remain distinct. Technical identities belong in optional details. A bounded relationship list should distinguish structure, source-backed relations and hypotheses, without claiming evidence proves a claim. The first owner-visible increment should precede secondary mapping and graph work.

The input is design guidance, not rendered UX acceptance. The delegate inspected archived evidence, not the new implementation or private data.

## First owner-preview journey increment, 2026-12-12

Scope: the first coherent library journey only (plan Task 1 plus the core artifact reader from Task 2). Graph/mapping scenarios, plugin import mapping, producer-unavailable toggle and the contribution re-registration experiment remain deferred. No commit was made; all changes sit uncommitted relative to archival base `4955e96`.

### What changed

- Replaced the clinical fixture universe with an invented municipal one: granted `collection-public-works` (500 deterministic document rows + 50 dataset rows + one empty KU, three folders) and `collection-transit` (3 documents); `collection-personnel` is a safe ungranted catalog entry. Featured artifacts: maintenance manual (two revisions with distinct prepared pages), JSON asset register, namespace-aware XML schedule with mixed content, CSV bridge readings and binary XPT pump telemetry (illustrative tables only), plus a transit guide.
- New `frontend/src/g003/demo/library.ts` (pure list query/sort/page/folder model, KU summaries, artifact view resolution) and `frontend/src/g003/LibraryViews.tsx` (catalog, collection overview, dense KU list, full artifact workspace with Prepared/Original source/Details tabs, prepared page navigation, JSON/XML trees, illustrative tables with local filter/paging).
- Nested routes `/showcase/collections/:c/ku/:ku[/artifact/:a]` in `demo/navigation.ts`; list query/status/folder/sort/page/selection live in the URL; scroll and selection restore on return (sessionStorage keyed by list state); push navigation resets scroll; Back/Forward verified.
- `Showcase.tsx`: rejected CollectionWorkspace removed, LibrarySection wired in, job cards now hide title/origin without a content grant and job-origin return restores the KU route with query/selection. Files/jobs each include one protected entry bound to the ungranted collection.
- Contributions rebased to the municipal universe; contextual entries now declare `compatible()` scope instead of appearing everywhere; the development term probe was removed from the product registry and its module deleted (preserved in Git history at `4955e96`). `terminologyScope.ts` and its test were removed with it.
- `showcase.css`: new library/reader styles appended using existing theme tokens; mobile hides secondary table columns and stacks the reader.

### Verification actually run (all exit 0)

- `npm run test:demo`: 68/68 (rewritten navigation/context/access/render suites + new `library-journey.test.mjs`: 500/50 determinism, paging/sort/folder filters, filtered-empty vs empty, wrong-revision/foreign-KU/denied resolution, historical-vs-active content isolation, XPT no-parse/no-locator labels, XML namespace/mixed-content rendering, RU labels).
- `npm run test:config`: 9/9. `npm run build`: tsc + vite OK; `dist` contains no `G003-SYNTHETIC-DEMO-ONLY`, `Riverbend` or `Terminology quick check` sentinel (production alias to ShowcaseDisabled intact).
- `python3 scripts/dev.py test-e2e`: 2/2 HTTP smoke (not a browser test). `git diff --check`: clean.
- Live browser (Playwright, dev preview on fixed port 5173, PID 1063766 verified as this checkout): catalog → collection → KU (500 rows, 25/page) → search `culvert` (50 of 500) → page 2 → open row at scroll 400 → back preserves query/page/selection/scroll; Back/Forward round trip preserves the same state; manual revision switch shows distinct historical text and Historical revision badge; wrong-revision direct URL → Context unavailable, no substitution; admin direct URL and live role switch while open → Access denied with no title/KU/quote leak; files/jobs under admin hide protected entries and origin links; viewer job-origin return lands in the dataset KU with query and selection; empty KU distinct in RU/dark; 390px list and reader show one surface with no horizontal overflow; zero console errors.
- Screenshots (synthetic content only): `docs/execution/reviews/G003/evidence/g003-b1-{manual-desktop,manual-mobile,list-mobile,xpt-desktop,empty-ru-dark}.png`.

### Known gaps / not verified

- Visual inspection of screenshots was not possible in this session (no image input); rendered UX acceptance and independent Terra/Luna reviews are NOT RUN. Accessibility-tree checks substitute for, but do not equal, visual review.
- Keyboard/focus traversal, 200% zoom, full RU/EN × light/dark matrix, screen-reader and physical touch: NOT RUN.
- Graph/evidence journey, plugin import mapping, producer-unavailable state, contribution re-registration experiment: deferred (secondary scope).
- Private-corpus realism checks: NOT RUN this increment; all fixtures are invented municipal content.
- Generic 497 document rows and 48 dataset rows intentionally have no prepared representation; they demonstrate honest unavailable states, not parsers. No production parsing, paging, auth or scale is claimed.
- Owner preview remains at `http://192.168.1.12:5173/showcase/collections` (HTTP 200 verified). No commit, merge or push performed.

## Independent early UX check

Terra inspected the actual catalog, collection, filtered KU list and manual reader at 1440 x 900 and selected views at 390 x 844. The library hierarchy is understandable and no product-direction blocker requires owner correction before continuing. On desktop, search, opening the manual, changing prepared page and returning with the query and selection worked. Two issues require correction: mobile list metadata is hidden without a clear indication, and the five-page navigation pushes reader content down the initial mobile viewport. This English/light check is not final UX acceptance; mobile keyboard, Russian, themes, zoom and remaining workflows were not evaluated.

## Coordinator verification after second implementation pass

- `npm run test:demo`: exit 0, 92/92; `npm run test:config`: exit 0, 9/9; `npm run build`: exit 0.
- `python3 scripts/dev.py test-e2e`: exit 0, 2/2 isolated frontend and API-proxy HTTP smoke checks; this is not browser acceptance.
- `git diff --check`: exit 0. Search of `dist` for the synthetic sentinel, Riverbend, Inspection digest and Package importer returned no matches.
- These checks do not replace independent engineering or rendered UX reviews.

## Graph boundary escalation

After two incomplete corrections, independent principal review identified the common cause: raw rejected relations still reached display and aggregate paths, and application summaries consumed a graph-display-limited set. The corrective direction is a complete role- and collection-validated relation projection: discard invalid edges before exposing any field, selection or count; resolve dependencies, processing outputs and optional evidence against the same accepted scope; and apply the graph display limit only after validation. Full accepted fixture counts remain separate from bounded graph display. This is a dev-only mock contract, not production authorization evidence. The engineering review records the concrete failing reproductions and remains FAIL until independently rechecked.

## Remaining B1 scenarios increment, 2026-12-12

Scope: both Terra corrections, the bounded graph/evidence journey, producer-unavailable state, plugin import mapping, contextual enrichment entry and the isolated contribution registration experiment. All changes remain uncommitted relative to archival base `4955e96`; prior WIP was preserved, not reverted. No commit, merge or push performed. The coordinator's instruction for this increment forbids commits; the plan's scoped WIP commit remains an owner/coordinator action.

### Terra corrections

- Mobile list metadata: each row now carries an inline format/status/updated/size line (`.ku-row-meta`) shown below 700px where the table columns are hidden. Verified computed `display: flex` at 390px and visible status text (`g003-b1-list-mobile-v2.png`).
- Prepared-page navigation: the five-entry page list was replaced by a compact page selector plus a collapsed "All prepared pages" disclosure; at narrow widths the reader content is ordered before the navigation. Measured at 390 x 844: reader content starts at y=422, page navigation at y=841 (`g003-b1-manual-mobile-v2.png`). Desktop keeps the full list inside the disclosure with the selector bar on top (`g003-b1-manual-desktop-v2.png`).

### Journey audit finding fixed

- An explicitly requested but unprepared document page (`docPage=17`, also out-of-range `99`) previously substituted the first prepared page with a label. It now shows only the honest "Page N is not prepared — nothing is substituted" state. Covered by updated `library-journey.test.mjs` assertions and browser checks. This was a material mismatch with the spec's no-substitution rule.
- Direct wrong-revision, foreign-KU/collection, denied-role and mismatched-evidence routes were re-audited against the new graph/evidence identities; all fail closed (existing navigation/context tests plus new graph tests).
- The reader's processing-record lookup now uses the resolved revision, so it also appears when the URL omits `sourceRevisionId`.
- The developer "Internal policy review" probe was removed from the product registry (module export retained for policy tests); Applications now lists only task-oriented examples.

### What was added

- `frontend/src/g003/demo/graph.ts`: pure bounded-graph model (scope limit 12, truncation flag), relation classes (structure / source-backed / hypothesis), exact endpoint revision/representation resolution, evidence targets, import mapping/record resolution, producer availability.
- Fixtures: four prepared relations in `collection-public-works` — JSON containment (structure), schedule→register asset reference (source-backed, evidence on the XML source text), readings→manual reference (proposed enrichment with evidence and a dependency), pump-gap→manual hypothesis (no evidence supplied, marked unavailable, draft lifecycle). One simulated multi-input import mapping (document + structured JSON + dataset inputs, required/optional, one missing required input, one unsupported optional archive) and one simulated completed import record linking input/output/representation/relation identities. All invented municipal content.
- `frontend/src/g003/GraphViews.tsx`: `/showcase/graph/:collectionId` route with an accessible relation list (class, kind, validation, origin, method, lifecycle, dependencies, exact endpoint identities, evidence link), scope/truncation and "locator does not prove truth" notes; artifact Relationships tab scoped to relations touching the artifact; evidence navigation opens the exact artifact/revision (prepared page or source text) with a quote banner and return-to-origin.
- Producer-unavailable simulated state (`producer=unavailable` utility, Developer controls toggle): retained sources, tables, provenance, graph and evidence stay readable; importer submission and enrichment rerun are unavailable with a reason; banners state it is a fixture toggle, not installation/removal/authorization.
- `demo/packageImporter.tsx`: "Inspection package importer" — simulated mapping with input roles, destinations (compatible KUs), expected outputs, missing/unsupported states and a not-ready batch state; submit is explicitly not wired; nothing claims upload, parsing or publication.
- `demo/relationshipEnrichment.tsx`: contextual entry only where enrichment relations touch the open artifact (verified compatible/incompatible cases); proposals stay visible when the producer is unavailable, rerun does not.
- `demo/inspectionDigest.tsx` + one registry import/entry: additional isolated contribution experiment. Verified by test that the shell contains no contribution-specific branch, the existing contributions module is untouched, discovery/launch/return work through the shared navigation, and admin denial leaks nothing.
- Graph crumb no longer exposes a protected collection title on blocked routes; graph without a collection segment resolves to not-found.

### Verification actually run (all exit 0)

- `npm run test:demo`: 92/92 (was 68 before this increment; new `graph-evidence.test.mjs` 12, `import-mapping.test.mjs` 8, `contribution-registration.test.mjs` 4).
- `npm run test:config`: 9/9. `npm run build`: tsc + vite pass; production `dist` contains no `G003-SYNTHETIC-DEMO-ONLY`, contribution label/ID, fixture name or relation ID (rg exit 1 = no match).
- `python3 scripts/dev.py test-e2e`: 2/2 HTTP smoke (not browser verification). `git diff --check`: clean.
- Actual browser (isolated headless Chrome via Playwright library; the shared MCP browser profile was locked by another session and was left untouched): 35/35 journey checks at 1440x900 and 390x844 — catalog/collection/list/filter/page/selection/nonzero-scroll return (scrollY=647 restored), prepared-page switch, unprepared page no-substitution, wrong-revision denial, graph classes/scope, evidence open+return, admin graph denial without leaks, producer-unavailable retained table, scoped relationships tab, processing record, task-oriented Applications, mapping states, importer return, digest render/denial, role revocation while open, files/jobs admin hiding, job-origin return with query+selection, Back/Forward, RU dark empty KU, mobile metadata/ordering/no horizontal overflow on list/reader/graph/mapping, zero console errors.
- Supplementary 8/8: 720x450 viewport (200%-equivalent layout) list and reader without horizontal overflow; keyboard skip-link → content focus; Enter opens a row and activates the Relationships tab; RU dark graph and mapping labels. Screenshots under `evidence/g003-b1-{graph-desktop,graph-mobile,graph-ru-dark,list-mobile-v2,manual-desktop-v2,manual-mobile-v2,mapping-desktop,mapping-mobile,mapping-ru-dark,zoom720-reader}.png`.
- Private corpus (doc 18): bounded local inventory only — 2059 files, formats include json/svg/docx/xpt/pdf; both corpus directories ignored, zero tracked paths; no names or content used in fixtures, screenshots or reports. Format-specific real-corpus viewer validation remains NOT RUN.

### Limitations / not verified

- Visual inspection of the new screenshots was not possible in this session (no image input); checks are DOM/accessibility/measurement based. Independent Luna engineering/QA review and separate Terra rendered UX review: NOT RUN (coordinator actions).
- "200% zoom" was exercised as a 720x450 layout viewport, not the browser's native zoom control; native zoom, screen-reader, physical touch and the full RU/EN x light/dark matrix remain NOT RUN.
- Graph scope truncation is unit-tested with an expanded synthetic relation set (19 relations → 12 shown, truncated flag); the shipped fixture has 4 relations, so the truncation label was not exercised in the browser.
- No production parsing, upload, publication, authorization, backend paging or graph traversal is claimed; all guards are mock guards over synthetic fixtures.
- Preview remains `http://192.168.1.12:5173/showcase/collections` (HTTP 200; listener PID 1063766 re-verified as this checkout's Vite on 5173). No additional preview processes or ports were started; the isolated verification browser was closed.

## Review-findings correction increment, 2026-12-12

Scope: all three findings of `corrected-b1-engineering-review.md` (two P1, one P2), plus the same defect classes found in related routes. Prior WIP preserved; no reverts of others' work, no commits, no private data. Only `frontend/src/g003` and `frontend/tests/demo` were edited (plus this report and evidence screenshots).

### P1 — Dataset summary XPT cross-artifact substitution (fixed)

- `demo/contributions.tsx`: `datasetSummary.compatible()` now requires the exact bridge-readings artifact/revision when the context carries `artifactId`/`sourceRevisionId`; the XPT workspace no longer offers the action (browser-verified: only Citation checklist and Relationship enrichment remain).
- `demo/contributionAccess.ts`: `resolveDatasetScope` rejects a context whose `artifactId` is not the dataset's source artifact, whose `sourceRevisionId` does not belong to that artifact, or whose provenance evidence revision differs from the requested revision. Direct `/showcase/app/contribution-dataset-summary` URLs carrying the XPT chain now render "Unavailable — The requested artifact is not the source of this dataset; no substitute dataset rows or provenance are shown for it." with no bridge rows, station names or provenance quote (browser-verified, viewer and admin). The exact bridge artifact/revision context still renders its own rows and provenance (browser-verified via the contextual launch).

### P1 — Graph relation foreign endpoint leak (fixed)

- `demo/graph.ts`: `resolveEndpoint` now takes the role and selected collection, resolves through `resolveArtifactAccess` (current authorization), and rejects endpoints owned by another collection even when that collection is granted. Invalid endpoints carry only `status` + a generic reason: no artifact object, title, revision, representation or endpoint IDs. Revision/representation mismatches mark the endpoint unavailable without substitution; missing artifacts are no longer fabricated with title placeholders. `relationsForArtifact` accepts a collection scope.
- `GraphViews.tsx`: `EndpointSummary` renders a safe "Endpoint unavailable (no content grant)" / "Endpoint unavailable" state; open actions require `status === 'ok'`; the artifact relationships panel scopes `relationsForArtifact` by collection.
- Same-defect sweep: `demo/relationshipEnrichment.tsx` resolved the other endpoint globally and printed its raw title/ID — it now resolves through `resolveCollectionGraph` and prints "unavailable in this collection scope" for anything not readable in scope; its `compatible()` and relation listing are collection-scoped. `demo/inspectionDigest.tsx` relation counts are collection-scoped.
- Adversarial regression tests use in-memory mutated copies of the synthetic world (no source fixture changes): ungranted foreign endpoint (denied, no metadata), granted-but-foreign endpoint (still rejected), wrong revision, wrong representation, missing artifact, rendered list leak checks, out-of-scope relation records excluded from artifact scope, enrichment view leak check.

### P2 — Job-origin nonzero scroll restoration (fixed)

- `demo/navigation.ts`: new pure `searchOriginTarget(origin, roleId)` maps a job origin to the collection/KU route with query, filters, selection and `scroll=<scrollTop>` (only for positive recorded positions); `Showcase.tsx` JobsSection uses it, and the existing scroll-restore effect consumes the param.
- Browser-verified on the fixed preview at 1440x480 (page tall enough to scroll): Jobs → "Return to originating search" lands with `q=bridge`, `sel=artifact-pw-bridge-readings-csv` and `window.scrollY === 180` (max scroll 296). At 1440x900 the filtered page fits the viewport, so the browser clamps to its max — expected platform behavior, not a lost value.

### Verification actually run (all exit 0)

- `npm run test:demo`: 108/108 (92 prior + 16 new regressions: 4 dataset-scope, 5 dataset-summary render/route, 6 adversarial graph/enrichment, 2 job-origin scroll; one prior render assertion updated to the new endpoint reason wording).
- `npm run build`: tsc + vite pass; `dist` sentinel search for `G003-SYNTHETIC-DEMO-ONLY`, `Riverbend`, `contribution-inspection-digest`, `Inspection package importer`: no matches (rg exit 1).
- `npm run test:config`: 9/9. `git diff --check`: clean.
- Browser (fixed preview `http://192.168.1.12:5173`, PID 1063766 cwd re-verified as this checkout): XPT source workspace without dataset-summary action; direct XPT dataset-summary app URL blocked with no content (viewer and admin); bridge contextual launch renders correct rows/provenance; job return scrollY=180 at 1440x480; graph route unchanged (4 in-scope relations); enrichment shows only the in-scope manual; digest counts scoped; evidence open + return round trip intact; zero console errors across the session.
- Screenshots: `evidence/g003-b1-fix-{xpt-summary-blocked,job-return-scroll180,graph-after}.png` (synthetic content only).
- Preview left running (HTTP 200 re-checked); verification browser closed. No commit, merge or push.

### Remaining gates

Independent re-review of these corrections, final rendered UX review and the owner visual checkpoint remain separate acceptance gates; this increment does not mark them passed. Adversarial coverage is at resolver/render level with mutated in-memory worlds; the shipped fixture is unchanged, so the invalid-endpoint UI state was not exercised in the live browser.

## Re-review finding correction increment, 2026-12-12

Scope: the remaining P1 of the targeted re-review in `corrected-b1-engineering-review.md` — invalid/unauthorized relation records leaked free-text metadata (`note`, `method`, technical details, kind, evidence action) through the graph list and enrichment view, and inflated digest counts. Root cause: endpoint hiding was applied per endpoint, while relation-derived free text and counts were still taken from the raw relation record. Fix: relation-level validity gate at the resolver, consumed by every relation-derived surface. Prior WIP preserved; no commits; no private data; only `frontend/src/g003` and `frontend/tests/demo` edited (plus this report).

### Root-cause fix

- `demo/graph.ts`: `ResolvedRelation` now carries `metadataAvailable` (both endpoints resolved `ok` for the selected collection and current role) and a generic `metadataReason`. New pure helpers `validRelationsForArtifact(world, roleId, collectionId, artifactId)` and `validCollectionRelations(world, roleId, collectionId)` return only endpoint-validated relations, resolved through the same `resolveCollectionGraph` access checks (no bypass, no substitution).
- `GraphViews.tsx` `RelationList`: when `metadataAvailable` is false the row shows only class/validation, the safe endpoint states and the generic withheld-metadata notice. `relation.note`, `relation.method`, `relation.kind`, the whole technical-details block (including relation ID and dependency IDs), and both endpoint-open and evidence actions are suppressed. Valid rows are unchanged. `ArtifactRelationsPanel` now lists only `validRelationsForArtifact` results and counts what it shows.
- `demo/relationshipEnrichment.tsx`: the view lists only validated enrichment proposals (`validRelationsForArtifact`); an invalid record contributes neither a row, nor a note, nor a count. `compatible()` also requires a validated enrichment relation. The view accepts an optional `world` prop (defaults to the shipped fixture) so adversarial worlds can be rendered in tests; `ContributionViewProps` gained the optional `world` field (additive, no shell changes).
- `demo/inspectionDigest.tsx`: hypothesis count and per-artifact relation counts derive from `validCollectionRelations` / `validRelationsForArtifact`; invalid records no longer inflate either. Also accepts the optional `world` prop for tests.
- Surface sweep: the only remaining relation-derived renders are `RelationList` (gated), enrichment (validated-only), digest (validated-only), artifact relationships panel (validated-only), and the import-record panel, which shows a recorded `relationIds.length` from the access-checked import record and links to the gated Relationships tab — it renders no relation free text or endpoint metadata.

### Genuine adversarial render tests (mutated in-memory worlds)

`frontend/tests/demo/graph-evidence.test.mjs`: the previously misnamed test now states it renders the unchanged fixture and asserts the valid proposal survives. Five new tests build mutated worlds containing a cross-collection relation whose `note` and `method` embed `CONFIDENTIAL-SECRET-NOTE` / `CONFIDENTIAL-SECRET-METHOD` and the protected title, and render actual components with those worlds:

- `RelationList` with the mutated scope: no secret note/method, protected title, endpoint IDs or relation ID anywhere in the markup; the withheld-metadata notice is present; valid relations keep their own notes and content.
- `RelationshipEnrichmentView` with `world` injected: no secret strings; proposal count stays 1; the valid manual proposal and its note survive.
- Artifact relationships scope (`validRelationsForArtifact` + rendered list): invalid relation excluded, valid one retained, no secrets.
- `InspectionDigestView` with `world` injected vs baseline: hypothesis tile and bridge relation count are numerically equal to the unchanged-fixture render (no inflation); no secrets.
- A second malformed record owned by the personnel collection with the secret note: excluded from the public-works scope, `GraphSection` and enrichment renders contain no secret text or foreign relation ID.

### Verification actually run (all exit 0)

- `npm run test:demo`: 113/113 (108 prior + 5 new adversarial render tests; one prior graph-row assertion updated because the invalid relation ID is now correctly withheld from details).
- `npm run build`: tsc + vite pass; `dist` sentinel search (`G003-SYNTHETIC-DEMO-ONLY`, `Riverbend`, `contribution-inspection-digest`, `Inspection package importer`): no matches (rg exit 1). `npm run test:config`: 9/9. `git diff --check`: clean.
- Browser on the fixed preview (port 5173, left running, HTTP 200 re-checked): graph shows all 4 valid relations with notes, details and actions intact; enrichment shows exactly 1 valid proposal with its note; digest shows 2 hypotheses and 1+1 dataset relation counts (unchanged from before the fix); artifact Relationships tab shows 1 relation with the evidence link; zero console errors. Verification browser closed.
- No commit, merge or push. Ready for independent re-review.

### Limitations

- The invalid-relation UI state is exercised through component renders with mutated in-memory worlds (the shipped fixture has no malformed edge), not through the live browser.
- The graph list still displays a placeholder row (class/validation + safe endpoint states + generic notice) for an in-scope record with invalid endpoints; it carries no record-derived free text. Counts on the graph scope label (`totalInCollection`) intentionally still describe the stored record count, including invalid ones, as scope coverage; digest and per-artifact counts exclude them.

## Escalated root-fix increment — complete authorized relation projection, 2026-12-12

Scope: principal-directed root fix after two failed correction attempts of the graph-boundary finding (latest re-review: "Targeted re-review — graph metadata and summary behavior"). Replaces per-endpoint hiding and metadata gates with one complete authorized projection consumed by every relation-derived surface. Prior WIP preserved; no commits; no private data; edits confined to `frontend/src/g003`, `frontend/tests/demo`, this report and one evidence screenshot.

### Architecture

- `demo/graph.ts`: new `projectCollectionRelations(world, roleId, collectionId)` builds the COMPLETE accepted relation set for the current role and selected collection. A relation is accepted only if both artifact endpoints resolve through `resolveArtifactAccess` for the current role, belong to the selected collection, and every supplied revision/representation is consistent (revision belongs to its artifact; representation belongs to that revision; endpoints without a recorded revision resolve the artifact's current revision). Rejected relations are dropped entirely — no row, class, validation label, note, method, IDs, counts or URL selection anywhere.
- Dependencies resolve only against the accepted set (`byId` map), never raw records; a rejected dependency contributes no kind/ID. Direct self/cyclic references are cut at render depth.
- Relation evidence resolves against the exact chain: current-role access, selected collection, and the evidence revision must equal one of the two resolved endpoint revisions. Missing/denied/foreign/mismatched evidence yields one generic unavailable reason with no identifier, quote, locator or action. Valid evidence (including evidence at a historical endpoint revision) keeps its locator and action.
- `resolveCollectionGraph` slices ONLY the accepted set for the 12-row display limit; `totalAccepted`/`truncated` describe accepted relations, never raw records. `GraphScope` also exposes the complete `accepted` array. `validRelationsForArtifact` and `validCollectionRelations` read the complete projection, so artifact panel, enrichment (list, count and `compatible()`), digest (hypothesis and per-artifact counts) never inherit the display window.
- `resolveImportRecord` filters recorded `relationIds` against the accepted projection: rejected relation outputs are excluded from processing counts.
- `GraphViews.tsx`: `RelationList` lost all invalid-row branches — every entry it receives is accepted; endpoint summaries always carry exact revision identity. `GraphSection`, `ArtifactRelationsPanel`, `RelationList`, `LibrarySection`/`ArtifactReaderView`/`ImportRecordPanel`, enrichment and digest views accept an optional `world` prop (defaults to the shipped fixture) so tests render actual components against mutated worlds; the shell passes nothing and behavior is unchanged.
- Producer-unavailable state and valid evidence actions are preserved (verified in tests and browser).

### Test coverage added (all on mutated in-memory worlds rendering actual components)

`frontend/tests/demo/graph-evidence.test.mjs` (113 → 124 tests; prior invalid-row tests rewritten to drop-entirely semantics):

- One shared mutated world rendered through GraphSection, ArtifactRelationsPanel, RelationshipEnrichmentView, InspectionDigestView and the processing record (LibrarySection details tab): each surface's DOM string-equals the clean-fixture baseline; PRIVATE note/method/dependency/evidence-ID sentinels and protected identities absent everywhere.
- Five rejection variants (foreign denied, foreign granted, missing artifact, wrong revision, wrong representation) each reproduce baseline DOM on all five surfaces.
- Rejected dependency: accepted row's details name only the valid dependency; rejected dependency kind/ID/note/method sentinels absent.
- Rejected processing output: `resolveImportRecord` filters it; rendered count stays 1; its ID/note absent.
- Foreign evidence on an accepted relation: generic unavailable reason without the evidence ID; quote/locator/revision sentinels and evidence action absent from the row.
- Evidence at a non-endpoint revision stays unavailable; evidence at the exact historical endpoint revision resolves and keeps its action.
- 5 invalid records before 12 valid ones: 12/12 shown, no truncation label, no invalid IDs rendered.
- Valid dependency beyond the 12-row window still resolves and renders in the accepted row's details.
- 13th valid late proposal: graph shows 12 of 13 (truncated), while artifact panel (2 relations), enrichment (2 proposals + note) and digest (3 hypotheses, bridge count 2) all include it.
- Role change to ungranted admin: all four relation surfaces deny with no titles/IDs; projection status denied.
- Producer-unavailable: accepted relations and valid evidence actions stay browsable; enrichment rerun unavailable, proposals visible.
- Invalid relation ID in `?rel=` selects nothing (no `selected` row class).

### Verification actually run (all exit 0)

- `npm run test:demo`: 124/124. `npm run build`: tsc + vite pass. `npm run test:config`: 9/9.
- `dist` sentinel search (`G003-SYNTHETIC-DEMO-ONLY`, `Riverbend`, `contribution-inspection-digest`, `Inspection package importer`): no matches (rg exit 1). `git diff --check`: clean.
- Browser on the fixed preview (port 5173, PID 1063766, left running, HTTP 200 re-checked): graph shows "4 verified relations" with intact notes, details, dependency and evidence actions; live role switch to synthetic platform admin on the open graph route → Context unavailable / Access denied with no rows or titles; processing record shows "Relationship outputs: 1"; producer-unavailable graph keeps all 4 relations and evidence actions; zero console errors. Screenshot: `evidence/g003-b1-projection-graph.png`. Browser closed after checks.
- No commit, merge or push. Ready for independent re-review.

### Notes and limits

- The graph count label now truthfully describes verified relations ("N verified relations…", "Showing 12 of 13 verified relations… the remaining verified relations stay available in artifact and application summaries") instead of raw record counts.
- Adversarial coverage renders actual components with injected mutated worlds; the shipped fixture is unchanged, so rejected-relation states are not exercisable on the live preview by design.
- `relationsForArtifact` (raw record helper) remains exported for the existing scope test but is no longer used by any product surface.

## Principal five-finding contract correction increment, 2026-12-12

Scope: all five findings of "Independent re-review of the collection relation projection" in `corrected-b1-engineering-review.md`. Root contracts corrected; all previous regressions preserved (124 prior tests kept, adapted only where the reviewed contract itself changed). No commits; prior WIP retained; edits confined to `frontend/src/g003`, `frontend/tests/demo`, this report and one evidence screenshot.

### Finding 1 — exact revision/representation/evidence contracts (fixed)

- `demo/graph.ts` `acceptEndpoint`: a genuinely omitted revision stays unknown (`revision?: DemoRevision`), with no active-revision substitution; blank artifact/revision/representation IDs and a representation supplied without a recorded matching revision reject the relation. `GraphViews.tsx` renders "revision not recorded" and suppresses the endpoint open action when the revision is unknown (`openEndpoint` requires a revision).
- Evidence projection now also requires a supported locator: `resolveEvidenceTarget(...).locatorKind === 'none'` (the binary XPT case) yields a generic unavailable reason — no evidence action in the graph row. `EvidenceLink` and the direct-route `EvidenceContextBanner` independently suppress action/quote for unsupported locators, so a pinned XPT evidence URL renders an unavailable notice with no quote and no banner. Prepared XML source-text, historical prepared-page and honestly-unprepared page states are preserved (regression-tested).

### Finding 2 — one injected world governs authorization, context labels and data (fixed)

- `demo/shared.tsx`: `useContextAuthorization(context, world)`, `ContextScopeBar`, `ContributionFrame`, `EvidenceQuote` and `CollectionChooser` accept the world (default: shipped fixture). All contribution views (enrichment, digest, citation checklist, dataset summary, importer, restricted probe) pass their `world` through authorization, frame and data. With the viewer's public-works grant removed in a cloned world, enrichment and digest now render Access denied with no artifact title, collection title, revision label or counts from the default fixture (component test asserts absence of each).

### Finding 3 — sanitized projection shape and unambiguous IDs (fixed)

- `ResolvedRelation.relation` is now a `ProjectedRelation` (id, collectionId, kind, origin, validation, method, lifecycle, note) — raw `dependsOnRelationIds`, `evidenceId` and endpoint artifact IDs are no longer exposed. Dependencies are direct `{id, kind}` summaries resolved against the accepted set. `ResolvedImportRecord.record` is a projected copy whose `relationIds` equal the filtered set. The unused raw `relationsForArtifact` export was removed.
- Duplicate stable IDs within the selected collection reject ALL records carrying that ID before the index, counts or selection are built; blank relation IDs are rejected. Tests assert neither duplicate renders, `byId` has no entry, counts drop, and `?rel=<ambiguous id>` selects nothing.

### Finding 4 — processing links validated within the record's collection (fixed)

- `resolveImportRecord` checks input and artifact-output ownership against `record.collectionId` plus current-role access, exact revision-to-artifact identity, and representation-to-revision identity. Failures return neutral unavailable reasons without identifiers. A foreign-but-granted transit input/output inside the public-works record renders "cannot be verified for this collection and role" with no transit title or revision label; the valid in-collection output survives (component test on the mutated world).

### Finding 5 — confirmed enrichment is never an unreviewed proposal (fixed)

- `relationClass` returns `confirmed-enrichment` for confirmed enrichment (new "Reviewed enrichment" label + CSS using existing tokens); proposed source relations classify as hypothesis. Enrichment proposal lists and `compatible()` require `origin === 'enrichment' && validation === 'proposed'`. Digest hypothesis counts already keyed on `validation === 'proposed'` and stay correct. Tests: a confirmed edge renders "Reviewed enrichment"/confirmed with no "Proposed hypothesis" or "proposed — unreviewed" on its row, is absent from the enrichment proposal list/count, does not inflate digest hypotheses, still counts as a verified relation, and a confirmed-only artifact shows "No proposals for this artifact".

### Verification actually run (all exit 0)

- `npm run test:demo`: 131/131 (124 prior + 7 new reviewer-scenario tests; three prior tests adapted to the corrected contracts: dependency summaries, confirmed classification, removed raw helper). New tests render actual components on mutated in-memory worlds: omitted/blank/orphan identities, unsupported XPT locator (graph row + direct pinned route), XML/historical/missing-page preservation, same-role grant removal (enrichment + digest + graph, including context labels), sanitized shape + duplicates + blank IDs, foreign granted processing links + mismatched representation, confirmed enrichment across graph/enrichment/digest/compatibility.
- `npm run build`: tsc + vite pass. `npm run test:config`: 9/9. `dist` sentinel search: no matches (rg exit 1). `git diff --check`: clean.
- Browser on the fixed preview (port 5173, left running, HTTP 200 re-checked): graph shows 4 verified relations; XML source-text evidence opens the exact revision with quote and returns to the graph; live viewer→admin role change on the open graph denies with no rows/titles and switching back restores content; enrichment shows exactly 1 proposed row; processing record shows the valid output and "Relationship outputs: 1"; zero console errors. Screenshot: `evidence/g003-b1-contract-fix-processing.png`. Browser closed.
- No commit, merge or push. Ready for independent re-review.

### Limits

- Mutated-world cases (grant removal, duplicates, unsupported locator, confirmed enrichment, foreign processing links) are exercised through actual component renders with injected worlds; the shipped fixture is unchanged, so these states are not reproducible on the live preview by design. Live browser checks cover the shipped-fixture behaviors and role transitions.

## Follow-up two-finding correction increment, 2026-12-12

Scope: both findings of "Independent follow-up on the five projection findings" in `corrected-b1-engineering-review.md`. All 131 prior tests preserved; no commits; prior WIP retained; edits confined to `frontend/src/g003`, `frontend/tests/demo`, this report and one evidence screenshot.

### P1 — rejected processing input metadata (fixed at the projection contract)

- `demo/graph.ts` `resolveImportRecord`: a rejected input (denied, foreign granted, or revision mismatch) now returns only a neutral `unavailableReason` — no `label`, no `fileName`, no artifact/revision objects. `ResolvedImportRecord.record` is a fully projected shape: `inputs` entries carry label/filename only when the link resolved (empty object otherwise), `outputs` entries carry only `{ available: boolean }`, and `relationIds` equal the filtered accepted set. No raw rejected artifact/revision/representation ID survives anywhere in the result.
- `LibraryViews.tsx` `ImportRecordPanel`: a rejected input renders "Input: <neutral unavailable reason>" with no label or filename; the valid input keeps its full label, filename and resolved link.
- Tests: the prior foreign-processing test now asserts absence of the label (EN+RU), filename sentinel and IDs in both the rendered DOM and `JSON.stringify` of the projection, plus empty projected record entries. A new test covers denied-personnel and wrong-revision input variants with unique `SECRET-DENIED-*` / `SECRET-WRONGREV-*` label/filename sentinels and protected IDs, asserting absence in DOM and projection while the valid bridge input survives.

### P2 — unprepared-page evidence navigation (fixed)

- `GraphViews.tsx` `EvidenceLink`: a prepared-page locator now always passes `docPage=<recorded page>`, whether or not the page is prepared. Clicking page-17 evidence reaches the reader's existing honest "Page 17 is not prepared / Nothing is substituted" state; page 1 is never substituted under the page-17 quote.
- Tests assert the actual reached reader, not a boolean: the action's search carries `docPage=17`, the direct route resolves ok, and the rendered reader shows the unavailable state with no "Prepared sample · page" eyebrow and no page-2 text. A control test renders the exact historical prepared page (revision 1, page 2 of 44, 12-month text, no 6-month leak) and the XML source-text route (retained excerpt with the exact task reference).

### Verification actually run (all exit 0)

- `npm run test:demo`: 134/134 (131 prior + 3 new: denied/wrong-revision input sentinels, reached page-17 reader, historical/XML navigation control; the prior foreign-processing test strengthened in place).
- `npm run build`: tsc + vite pass (one unused import removed). `npm run test:config`: 9/9. `dist` sentinel search: no matches (rg exit 1). `git diff --check`: clean.
- Browser on the fixed preview (port 5173, left running, HTTP 200 re-checked): direct `docPage=17` URL with pinned manual revision/evidence renders "Page 17 is not prepared" with no prepared sample; bridge Details processing record shows the valid input label/filename and "Relationship outputs: 1"; historical revision 1 page 2 renders its own 12-month text; real click on the XML source-text evidence action opens the exact schedule revision with quote and return control; zero console errors. Screenshot: `evidence/g003-b1-followup-xml-evidence.png`. Browser closed.
- No commit, merge or push. Ready for independent retest.

### Limits

- Rejected-input variants are exercised through actual component renders and projection assertions on mutated in-memory worlds; the shipped fixture's processing record contains only the valid bridge input, so the neutral rejected-input row is not reproducible on the live preview by design. The live browser covers the shipped record, the unprepared-page reader state, and historical/XML navigation.
