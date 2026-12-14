# Focused technology coverage and component reuse review

Technical evidence retained; old UI/scheduling recommendations are superseded by ADR-0007 and, after owner acceptance, ADR-0008. [Original dated report](https://github.com/al-garik/ks-rag-platform/blob/44d420414ce562b59663a66c642f66aaed0b9899/research/2026-12-13-TECHNOLOGY-COVERAGE-REUSE.md). Read only the technical portions relevant to the current task.

Date: 2026-12-13. Scoped desk research; no dependencies installed, no storage replacement
proposed, and no runtime probes executed. Version/license metadata was checked against package
registries and source/license repositories on this date; documented behavior is not treated as
verified runtime behavior. Recheck mutable version and license facts at the owning gate. This
review recommends candidate reuse and timing only; it does not select or install components.

Decision timing (as requested; distinct from candidate quality):

- **A — Early foundational decision:** settle before a dependent schema, API or service contract.
- **B — Early architectural awareness:** understand now; selection remains with the named gate.
- **C — Just-in-time selection:** choose when the implementation requirements are concrete.
- **D — Not justified:** reject or defer because it duplicates accepted services, adds unjustified
  infrastructure, conflicts with policy, or lacks enough value.

Candidate postures in the knowledge tables use words such as “preferred candidate”, “conditional”,
“defer” and “reject”; these are not the A/B/C/D timing classes.

These timing classes preserve existing ownership; they do not prescribe a separate research goal
for every library. Consequential shared dependencies use their applicable research/decision gates.
Small, well-understood support libraries may be assessed and adopted inside their owning
implementation goal with proportionate engineering, security, license and verification checks.

## 1. Understanding check

- Objective: map which libraries can serve ingestion (formats/structure/tables/locators),
  tabular/columnar processing, code parsing, enrichment (deterministic/statistical, entity
  resolution, schema matching, profiling, incremental recompute) and access/query/graph/evidence,
  without touching accepted storage ownership (PostgreSQL control, per-collection ArcadeDB,
  ClickHouse analytical, undecided blob backend owned by G020).
- Contracts applied: FOUNDATION invariants 1–15; ADR-0001 P1 (sealed publication, per-capability
  search isolation); ADR-0005 (domain independence, corpus substitution check); docs 02 (typed
  entities, distinct locator kinds, generation semantics), 03 (publication protocol, ClickHouse
  physical model), 04 (layout vs semantics vs observations; OOXML authoritative for DOCX),
  05 (plugin contracts, enrichment rules, incremental execution), 06 (operation taxonomy,
  restricted AST Data API), 10 (native-first ArcadeDB), 11 (R-gates, negative acceptance cases).
- Failure cases carried: merged-span duplication, repeated headers as data, cross-fragment
  continuation ambiguity (A08); leading-zero identifiers, NULL vs "NA", fanout joins, resource
  truncation (A09); false identity merge, stale-edge invalidation on replacement (A10);
  plugin removal preserving standard reads (A11); uploaded code never executed (invariant 9).
- ADR-0005 substitution check: the preferred format/operation candidates below are domain-neutral.
  Any specialized statistical-data, source-code or report-format support stays within an
  appropriate extension; it creates no core requirement. The supplied corpus is validation
  evidence only and establishes coverage only for its own scenarios (doc 11).

## 2. Current state (verified locally)

- Backend deps (`pyproject.toml`): Python pinned 3.12.16; fastapi 0.167.0, uvicorn 0.56.0,
  pydantic 2.14.4, asyncpg 0.32.0; dev pytest/httpx. **No parsing, tabular, code-analysis or
  enrichment library exists yet** — this review fills a genuine gap, not a duplication.
- Frontend deps: React 19.3.1, Vite 8.4.2, TS 5.9.3 (UI components governed by ADR-0003/0004,
  out of scope here).
- Pinned services (`compose.yaml`, digest-pinned): postgres 18.7-alpine3.24,
  arcadedb 26.12.1, clickhouse-server 26.11.16.15, valkey 9.2.2 (optional profile).
- Private corpus: used only as one authorized integration-validation source under doc 18. Its
  domain and format mix do not establish universal component requirements. Any source-specific
  parser or dictionary work stays in a format/plugin boundary; its content license is separate
  from software licensing. This report does not disclose its inventory or contents.

## 3. Decisions and capability coverage

| Capability | Accepted / provisional coverage | Installed or prior evidence | Open point and owner |
|---|---|---|---|
| Control state and stores | PostgreSQL control/publication authority; ArcadeDB per-collection graph/native search; ClickHouse analytical values; optional Valkey is only a wakeup candidate. | G001 accepted pins and G005/G007/G010 proposals; `asyncpg` installed. | Preserve ownership. G019 selects DB access/migrations before schemas; G020 selects blob backend before persistent ingestion blobs. |
| API, schemas and UI foundation | FastAPI/Pydantic emits OpenAPI; React/TypeScript frontend; Mantine is retained as a technical primitive choice; no old visual baseline. | Pinned minimal dependencies; no generated TypeScript API client. | Add a lightweight compatibility/versioning convention with the first real route; generated TS types/client are C at first consumer (S02 (G011 technical scope)). Do not add a generic API framework. |
| Identity and administration | Roles, invite-only registration, explicit collection grants, revocation and no implicit admin content access are accepted. | No auth/password/session dependency installed. | G009 determines binding, session, recovery and egress policy before G011; G011/G018 implement identity/admin. G014 selects credential custody before registry schema. |
| Model registry and Gateway | Shared registry, sole Gateway, global admission, durable effect identity and strict uncertainty handling are accepted responsibilities. LangGraph is provisional only for agent orchestration. | No provider SDK/Gateway dependency installed. | G008/G009 evidence → G014 configuration → G016 provider path; G022 extends it for job fences. Avoid per-feature SDK retry/admission/gateway duplication. |
| Jobs, events and plugins | PostgreSQL remains job authority; one Job Manager/event path; trusted installed plugins use versioned contracts, canonical retained knowledge remains producer-independent. | No production job manager, plugin SDK or conformance package installed. | G007/G017 own job/replay; R07 (future owning goal) validates plugin compatibility before SDK freeze; G025 is tool registry, not general plugin SDK. |
| Parsing, analytics and enrichment | Native data stores and knowledge contracts own published truth; evidence, exact operations, hypotheses and incremental replacement semantics are already specified. | No parsing, tabular, code-analysis or enrichment library installed. | R04/R05/R06/R07/R13 have no goal files yet; detailed choices wait for bounded goals after prerequisites, especially G020. |
| Source identity, version comparison and deduplication | Immutable source revisions, content digests and contextual identities are contract-owned. Format-aware diffs are specialized interpretation. | Standard-library hashing is sufficient for digests; no general diff package is installed. | Do not add a deduplication service or collapse distinct source identities; reuse bytes only under accepted collection rules. Add format-specific comparison only where a supported workflow needs it. |
| Metadata extraction | Shared typed provenance/metadata fields are core contracts; domain-specific interpretation belongs to extensions. | Pydantic is already installed for validation. | Do not adopt a universal metadata-extraction framework or bake corpus-specific fields into core. |
| Archive/package inspection | Not a new service: standard ZIP/TAR readers can enumerate untrusted package contents. | No archive dependency installed. | B awareness before package-ingestion contract; C choose primitives in future R05 owner. Enforce path normalization, symlink policy, nesting/member/expanded-size limits and safe extraction isolation. Never execute package contents. |
| Plugin discovery and lifecycle | Versioned manifest, admin-controlled lifecycle, trusted code, capability validation and standard-reader fallback are specified. | No plugin framework/SDK installed; G025 owns only the later tool registry. | R07 conformance gate before SDK freeze (no goal file yet). Candidate approach: native Python package metadata plus platform manifest validation; avoid microfrontend/runtime code-loading frameworks. |
| Agent workflow | Platform-owned authorization, Gateway, job, tool and workspace contracts; LangGraph is provisional lead under R15. | No orchestration dependency installed. | B awareness of checkpoint/replay/re-execution limits; R15 owns selection and conformance. Do not select or wire an engine before its security, effect and durable-job boundaries are proven. |
| Verification and operations | Existing `pytest`/`httpx` and frontend tests, pinned Compose environment, synthetic fault acceptance; logging has no shared production convention yet. | No property-testing, metrics or structured-logging package installed. | Use deterministic integration/failure tests first. Add property tests for concrete invariants; define minimal redaction/correlation with owning services. No telemetry service prerequisite. |

Most important already-owned reusable implementations are the accepted stores, Pydantic/FastAPI,
and the contracts for publication, exact operations, job/event authority and Gateway admission.
Incremental recomputation and dependency tracking have accepted ownership and correctness
requirements, but their implementation approach is not established by this review. No additional
framework is currently justified; G017 and the owning enrichment goal may evaluate reusable
components if they improve correctness or reduce maintenance while preserving platform authority.

## 4. Early foundation candidates and timing

| Finding / candidate | Placement and rationale | Timing and owner | Limits / schedule impact |
|---|---|---|---|
| SQLAlchemy Core async with `asyncpg` + Alembic | Embedded DB access/migration libraries; preserve explicit SQL for critical transactions. Avoid custom migration tooling. | **A — G019**, before G023 and any persistent control-plane schema. | Strong documented fit, but compatibility, transaction and migration recovery still require G019 evidence. S01 uses the existing candidate evidence and a focused compatibility/migration proof. ORM is optional. |
| Identity policy: opaque revocable server-side sessions; vetted password hashing; one-time hashed invitation/recovery tokens | PostgreSQL session/identity service using standard cryptographic primitives; candidate `argon2-cffi` for Argon2id. Signed-cookie-only sessions cannot provide server-side immediate revocation. | **A — G009 policy/owner gate before G011 schema; C — exact libraries in G011.** | Current project docs name the policy questions but have not accepted exact mechanism choices. Rate limiting must work across processes; an in-memory limiter is unsuitable. No auth framework is justified without a demonstrated contract fit. |
| Registry credential custody with authenticated encryption and deployment-managed key or approved secret reference | Embedded cryptography library (candidate `cryptography` AEAD), keys outside DB/repo; no mandatory vault service. | **A — G014 custody decision before registry schema; C — library details in G014.** | Key provisioning, rotation, backup and recovery remain material; missing/wrong key must fail closed. G014 already owns it. |
| Provider transport and adapters | One Gateway-owned async HTTP client with bounded timeouts/response, TLS verification and deny-by-default egress. Start with thin operation adapters and Pydantic validation; adopt vendor SDK only if operation coverage justifies it. | **A — G009 egress policy before G016 Gateway contract/calls; G016 records client/adapter choice before provider calls.** | SDK retries must not bypass durable effect identity/capacity. G016's evidence and principal review gate all real calls. No direct admin probes. |
| Typed browser API client | Generate TS types from FastAPI OpenAPI (candidate `openapi-typescript` + small fetch wrapper) at real API verticals. | **C — first API consumer, S02 (G011 technical scope).** | The current health endpoint has a narrow liveness meaning; don’t infer DB readiness. Avoid generating unused clients or adopting a heavy query framework without workflow need. |
| Typed runtime configuration | Existing Pydantic validation or `pydantic-settings` at service boundary. | **C — G023.** | Product model registry remains PostgreSQL-owned (G014); configuration files do not become a parallel runtime registry. |
| Structured logs, redaction, metrics | Start with stdlib logging plus explicit redaction/correlation; consider `structlog` inside Gateway if it materially simplifies safe diagnostics. Instrument existing services before considering an observability service. | **C — G016 / actual service goals.** | No metric/logging platform is a prerequisite. Never emit secrets, source text or corpus details by default. |
| Property-based and fault testing | Existing pytest/httpx and deterministic fake services; add Hypothesis only where generated input spaces help validate parsers, state transitions or restricted query ASTs. | **C — owning gate/implementation.** | Does not replace integration, concurrency, restart, authorization or provider-effect tests. |

Registry snapshots are time-sensitive, not decisions. In particular, re-check the currently
maintained HTTP client/SDK ecosystem at G009/G016 activation rather than inheriting an old
assumption about one client being the uncontested standard. No production dependencies were
installed for this review.

## 5. R01–R14 ownership map

| Research | Owning goal(s) | State |
|---|---|---|
| R01 ArcadeDB capabilities | G005 | proposed |
| R02 publication/search isolation | G006 | proposed; Sol gate |
| R03/R10 narrow namespace | G010 | proposed |
| R03 full lifecycle / R10 Data API correctness | **no goal file yet** (post-G012 analytics goals undecomposed) | gap |
| R04 report layout / R05 parser+locators | **no goal file yet**; ingestion goals gated by G020 blob decision | gap |
| R06 retrieval quality | **no goal file yet** | gap |
| R07 plugin compatibility | **no goal file yet** (SDK phase 2) | gap |
| R08 durable jobs | G007 → G017 | proposed |
| R09 capacity | G008 → G016/G022 | proposed |
| R11 components | R11 remains capability-specific in real product increments | closed/deferred |
| R12 stack/storage | G001 complete; blob backend G020; PG tooling G019 | accepted/proposed |
| R13 enrichment quality | **no goal file yet** | gap |
| R14 auth/egress early | G009; full restore later goal | proposed |

Consequence: no candidate below may be adopted before its owning gate exists and runs.
The R04/R05/R06/R07/R13 goal gap should be closed when Phase 2 ingestion/enrichment is
decomposed; G020 already blocks persistent-blob-dependent ingestion.

## 6. Knowledge component candidates by area

### 6.1 Formats, structure, tables, locators (R04/R05; G020 prerequisite chain)

| Candidate | Version / license (verified 2026-12-13) | Candidate posture | Evidence and limits |
|---|---|---|---|
| python-docx + lxml + defusedxml | 1.2.0 MIT; 6.2.1 BSD-3; 0.7.1 PSF | Preferred candidate | Authoritative OOXML path per doc 04: direct `w:tbl`/`gridSpan`/`vMerge` inspection with element-path locators. python-docx alone does not expose full grid semantics; walk OOXML via lxml. Untrusted XML: defusedxml, no external entities. Negative cases: gridBefore/gridAfter offsets, vMerge continuation, one-based vs zero-based locator convention tested against XML (doc 04). |
| Docling (+docling-core, docling-parse) | 2.158.0 / 2.110.0 / 7.29.1, all MIT; repos active (pushed 2026-12-11/12) | Conditional | Official docs: DoclingDocument pydantic model, ProvenanceItem (bbox, charspan, page_no), TableCell with half-open span offsets; MSWord backend handles gridBefore/gridAfter and vMerge continuation. Limits: `TableData.grid` **repeats a spanned cell at every covered position** — direct conflict with doc 04 merge-anchor/no-duplicate-observation rule unless mapped; no logical continuation-table reconstruction across fragments; PDF pipeline pulls ML models (weights licensing + local-endpoint-only for Confidential, resource cost). Doc 04 already positions it as supplement, not authority. Gate: R05 vs native OOXML on the 144/216-cell fixture. |
| openpyxl | 3.1.5 MIT | Preferred candidate | XLSX merged cells, formulas as text with separate cached values (doc 04 spreadsheet rule); does not execute formulas/macros — matches invariant 9. |
| pyreadstat | 1.3.8; PyPI Apache-2.0, repo LICENSE confirms Apache-2.0 + bundled ReadStat (MIT) | Conditional format-plugin candidate | Reads several statistical table formats with metadata such as value labels and user-missing codes, which could preserve typed source semantics within a specialized plugin. Verify row counts, date bounds, missing-value handling and identifiers against independent fixtures before publication; upstream describes the package as not validated. Adoption is not a core requirement and is not inferred from the supplied corpus. |
| xport | 3.6.1 MIT | Defer | Pure-Python XPT fallback if pyreadstat fails a probe; verify v5/v8 coverage at the gate. |
| pypdf / pdfminer.six / pdfplumber | 7.3.1 BSD-3; 20260107 MIT; 0.11.11 MIT | Conditional | PDF text + geometry for page/bbox locators (doc 02). pdfplumber exposes char/rect coordinates suited to cell-geometry proposals; all propose, review decides (doc 04). Gate R05 on representative PDFs plus synthetic scans; OCR path separate. |
| PyMuPDF | 2.2, dual AGPL-3.0 / Artifex commercial | Not selected for default core path | AGPL permits commercial use, with source and network-use obligations; a commercial license is an alternative. Assess obligations against the intended distribution model at adoption. This review found no unique need to accept that compliance burden for the default extraction path. |
| unstructured | 0.27.39 Apache-2.0 | Defer | Broad format coverage overlaps Docling + native paths; locator precision weaker than the contract needs; no gap it uniquely fills. |
| markitdown | 0.1.10 MIT | Reject for canonical extraction | Lossy text conversion drops structure/locators; conflicts with evidence invariants. At most a derived-text utility later. |
| magika + charset-normalizer | 1.0.3 Apache-2.0; 3.5.3 MIT | Conditional | Content-based media-type/encoding detection at the untrusted-upload boundary; never trust extension or declared MIME. Small local model; verify weights license at pin. |

### 6.2 Code parsing (R05/R07 scope)

| Candidate | Version / license | Candidate posture | Evidence and limits |
|---|---|---|---|
| tree-sitter + tree-sitter-language-pack | 0.27.0 MIT; 2.2.0 MIT | Preferred candidate | Incremental AST parsing with byte/point offsets → doc 02 code line/char locators; static symbol/import extraction, never execution (invariant 9). Pack covers 426 languages incl. R (r-lib/tree-sitter-r, MIT, ABI 14; grammar last push 2026-06-22 — moderate maintenance, verify parse coverage on relevant source corpus at the gate). Per-grammar licenses vary; audit each pinned grammar. |

### 6.3 Tabular/columnar processing (R03/R10; G010 → analytics goals)

| Candidate | Version / license | Candidate posture | Evidence and limits |
|---|---|---|---|
| pyarrow | 26.0.1 Apache-2.0 | Preferred candidate | Arrow interchange + Parquet read/write with row-group metadata → doc 02 Parquet row-group/ordinal locators, doc 03 streaming batches (no whole-corpus RAM). |
| polars | 2.2.0 MIT; Python ≥3.11 (host 3.12 OK) | Preferred candidate (ingestion-side) | Typed transforms, Decimal support, lazy/streaming. v2 upgrade guide documents a streaming engine that does not guarantee row order for joins/group_by/unpivot — deterministic `_row_id` assignment (doc 03) must sort explicitly or pin an appropriate engine; verify exact behavior at adoption. Ingestion normalization only; ClickHouse remains analytical authority. |
| pandas | 3.1.2 BSD-3 | Conditional | Interchange where a producer (pyreadstat) returns pandas frames; prefer Arrow at boundaries. |
| clickhouse-connect | 1.14.0 Apache-2.0 (official ClickHouse client) | Preferred candidate | Parameter binding, Arrow streaming for the adapter; verify against pinned 26.11 server in G010/R03. |
| sqlglot | 30.40.0 MIT; active (pushed 2026-12-12) | Conditional (compiler emission) | Build/serialize restricted ClickHouse SQL from the platform's typed AST (doc 06). Parser is deliberately lenient: use it to emit SQL from platform-constructed expression trees with an allowlisted node set; never parse user SQL and trust acceptance. Injection/resource negative tests remain R10 acceptance. |
| DuckDB | 2.0.1 MIT | Conditional (worker-local only) | Not a storage or analytical-engine candidate (doc 03). Consider only as embedded compute inside an enrichment worker on an authorized pinned snapshot (e.g. if Splink requires it). Requires explicit owner resolution of the doc 03 boundary; data never gains authority there. |
| chdb | 4.5.1 Apache-2.0 | Defer | Embedded ClickHouse could ease local semantics tests but risks divergence from the pinned server; R10 must run against the real pin. |
| Native ClickHouse exact ops | pinned 26.11.16.15 | Preferred (native-first) | Existing contracts can use ClickHouse exact distinct/quantile and explicit join/null semantics; verify required behavior in R03/R10 against the pinned server. No extra analytical engine needed. |

### 6.4 Enrichment: entity resolution, schema matching, profiling, incremental (R13; goal gap)

| Candidate | Version / license | Candidate posture | Evidence and limits |
|---|---|---|---|
| rapidfuzz | 3.14.7 MIT | Preferred candidate | Deterministic string similarity for candidate shortlists and blocking. Never substitutes exact identifiers; scores are evidence, not identity. |
| Splink | 5.0.0 MIT (v5 released; repo active) | Conditional (plugin/worker, R13 gate) | Probabilistic linkage and reviewable hypotheses fit the no-auto-merge rule. No ClickHouse backend; DuckDB/Spark are documented paths. Snapshot access, resource footprint and false-merge rates need R13 evidence. |
| skrub (Joiner/fuzzy_join) | 0.12.0 BSD-3 | Conditional | Candidate generation with per-match distances; auxiliary table memory and nearest-neighbor cost need measurement. Never a semantic join on names alone. |
| valentine | 1.1.1 Apache-2.0; repo active | Conditional (research maturity) | Schema-matching hypotheses with matcher scores; measure false matches on synthetic and unrelated corpora before use. |
| datasketch | 2.0.0 MIT | Conditional | MinHash/LSH can bound candidate pairs; require deterministic seeds and R13 scale evidence. |
| pandera | 0.36.0 MIT | Conditional | Dataframe-level validation before staging; complements rather than replaces store-side validation. |
| ydata-profiling | 4.18.4 MIT | Defer | Report-oriented and pandas-bound; bounded profiles are cheaper to compute deterministically in accepted stores. |
| great-expectations | 1.25.0 Apache-2.0 | Defer | Adds a broad validation framework where bounded contract checks may suffice. |
| soda-core | 4.34.0; PyPI license "Proprietary"; repo LICENSE = Elastic License 2.0 | Not selected | Elastic License 2.0 is not OSI-approved open-source; it permits some commercial self-hosted use but includes restrictions. It does not fit the project's accepted free/open-source dependency policy for the default core path. |
| rdflib | 7.6.0 BSD-3 | Defer | Possible vocabulary-plugin dependency only if RDF/SKOS source support requires it. |
| Incremental recompute and dependency tracking | — | Contract-owned; implementation open | Doc 05 specifies outbox-driven, checkpointed, idempotent recomputation and dependency invalidation. No additional framework is currently justified; evaluate reusable components within G017 and the future enrichment goal if they fit scoped snapshots, generation-keyed outputs and current authorization. |

### 6.5 Access, query, graph, evidence (R01/R02/R06; G005/G006)

- Native-first stands (doc 10): ArcadeDB 26.12.1 exact/BM25/dense/sparse/fusion and traversal
  are the access path; no external graph or vector library is justified before R01/R02 fail a
  specific requirement. gensim (LGPL-2.1, last push 2025-11) is at most a deferred BM25 fallback
  if the native lexical leg fails its gate, with LGPL obligations recorded.
- Evidence resolution stays platform-owned (doc 02 locator kinds); the A/B parsing libraries
  above supply the coordinates. No evidence-layer library gap found.
- Embedding/rerank models are Gateway/registry concerns (G014/G016), not libraries adopted
  here; sentence-transformers (Apache-2.0) is a plausible local-endpoint serving component
  later, with per-model weight license audit — out of this review's adoption scope.

## 7. A/B/C/D decision timing

| Class | Finding | Owner and reason |
|---|---|---|
| **A — Early foundational decision** | Choose established PostgreSQL access/migrations; settle identity/session/recovery and invitation policy; settle credential storage/key custody; settle deny-by-default egress/transport contract. | **G019** precedes G023 and all persistent schemas; **G009** policy precedes G011 identity schema and G016 provider effects; **G014** custody choice precedes registry schema. These are already named prerequisites, not new goals. Evaluate SQLAlchemy Core async with `asyncpg` + Alembic; retain explicit SQL for critical transactions. |
| **B — Early architectural awareness** | Canonical-vs-derived parser provenance; relation validation by type/evidence; exact analytics distinct from retrieval; extension interoperability; agent-engine checkpoint/effect boundary; options for incremental dependency tracking. | R04–R15 gates and future bounded implementation goals. These shape later contracts without adding unrelated prerequisites. The ordered roadmap assigns R04/R05/R06/R07/R13 to actual consumer stages. |
| **C — Just-in-time selection** | Password-hashing/session/token and credential-encryption libraries; typed OpenAPI client; config helper; HTTP client/SDK per operation; logging/metrics and property testing; parsers, columnar transforms, matchers, profile/validation and any incremental/dependency-management helpers. | Select inside **G011/G014/G016/G017/G023** or future owning ingestion/analytics/enrichment goals after proportionate evidence. Avoid selecting a catalog of libraries now. |
| **D — Not justified** | New database/graph/vector/search service; separate job/event manager or provider gateway; external vault/telemetry service as a baseline requirement; user-SQL execution framework; automatic entity merge; dependencies whose license obligations/restrictions do not fit the intended distribution model; producer-specific canonical access. | Duplicates accepted ownership, creates unnecessary infrastructure, conflicts with policy/license or undermines standard access. Commercial-use permission, copyleft duties, deployment restrictions and product distribution compatibility are separate checks. Specialized extensions may use domain-specific tools behind supported contracts. |

## 8. Recommended negative cases for the owning gates

1. R05: Docling grid on the supplied fixture — assert 144 distinct measure-bearing cells, no
   duplicate observations from spans, repeated headers excluded; compare against
   `research/FIXTURE-RESULTS.txt` counts and native OOXML output.
2. If a format plugin selects pyreadstat, verify row-count/value, leading-zero identifiers,
   out-of-range dates and user-missing codes against independent synthetic fixtures; do not make
   this a core or early-foundation gate.
3. R03/R10: distinguish source identity, derived-record identity, presentation order and
   transformation lineage. Cover duplicate source records and non-unique sort keys; ordering
   alone must not be treated as a stable identity mechanism. Verify any proposed identity with
   the owning goal; do not prescribe it here. For restricted queries, the platform owns its
   typed contract, authorization, allowed operations, AST validation and resource limits. If
   selected, SQLGlot only constructs/serializes SQL; it is not the safety boundary.
4. R13: assess deterministic and probabilistic findings by relation type, provenance,
   uncertainty and policy. Preserve the distinction between extracted structure, deterministic
   findings, inferred relations, labeled hypotheses, validated relations and confirmed
   assertions. Require human review only where the relation contract/policy requires it; an
   explicitly labeled hypothesis may be published as a hypothesis, never presented as confirmed
   fact. Prohibit unsafe automatic entity merging and hide stale current relations on replacement.
5. License review: assess commercial-use permission, copyleft obligations, deployment
   restrictions and compatibility with the intended distribution model separately. Recheck
   applicable software and model-weight licenses at adoption; no blanket claim that AGPL bars
   commercial use.
6. ADR-0005: validate shared components with an unrelated heterogeneous fixture as required by
   doc 11; the supplied clinical corpus alone establishes no general conformance.

## 9. Unresolved risks and open questions

- **Goal gap**: R04/R05/R06/R07/R13 have no goal files; candidates cannot be adopted until
  those goals exist and G020 (blobs) / G005/G006/G010 evidence lands.
- Docling/magika ML weights: license and local-only runtime for Confidential data unverified;
  resource footprint on the 2–4 CPU/1–2 GB compose envelope unmeasured.
- Splink-on-DuckDB inside workers needs explicit acceptance of the doc 03 boundary wording;
  snapshot export must pin generations and recheck authorization.
- pyreadstat upstream "not validated" disclaimer: independent verification is a hard
  publication prerequisite, not optional.
- tree-sitter R grammar maintenance is moderate (last push 2026-06-22); parse-coverage check
  on actual corpus scripts required before claiming code-structure completeness.
- Polars 2.x is new; pin exact version and re-run determinism checks on upgrade.
- All version/license facts are a 2026-12-13 snapshot; re-verify at adoption per doc 11.

## 10. Sources and evidence limits

- PyPI JSON metadata (version, license/expression, classifiers, requires_python) for Python
  packages above, fetched 2026-12-13. Reproduce with `https://pypi.org/pypi/<name>/json`.
- GitHub repo/license/release API: docling-project/docling (+docling-parse), py-pdf/pypdf,
  pdfminer/pdfminer.six, pola-rs/polars, moj-analytical-services/splink, delftdata/valentine,
  tobymao/sqlglot, Roche/pyreadstat (LICENSE text), sodadata/soda-core (LICENSE text:
  Elastic License 2.0), unionai-oss/pandera, skrub-data/skrub, r-lib/tree-sitter-r,
  ClickHouse/clickhouse-connect, RDFLib/rdflib, microsoft/markitdown.
- Official docs: docling-project.github.io (supported formats, DoclingDocument, TableCell/
  TableData reference, msword_backend source); pyreadstat.readthedocs.io + Roche/pyreadstat
  README (limitations); moj-analytical-services.github.io/splink (backends, inference,
  settings); docs.pola.rs/releases/upgrade/2; sqlglot.com (FAQ, AST primer);
  delftdata.github.io/valentine (matchers); skrub-data.org (Joiner);
  clickhouse.com/docs (uniqExact, JOIN types/strictness, join settings);
  docs.tree-sitter-language-pack.xberg.io (supported languages).
- Key source entry points: [SQLAlchemy async docs](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html),
  [Alembic async cookbook](https://alembic.sqlalchemy.org/en/latest/cookbook.html),
  [Docling documentation](https://docling-project.github.io/docling/),
  [pyreadstat docs](https://pyreadstat.readthedocs.io/), [Polars upgrade guide](https://docs.pola.rs/releases/upgrade/2/),
  [Splink docs](https://moj-analytical-services.github.io/splink/),
  [FastAPI OpenAPI docs](https://fastapi.tiangolo.com/),
  [tree-sitter language pack](https://docs.tree-sitter-language-pack.xberg.io/).
- Local: pyproject.toml, package.json, compose.yaml, research/FIXTURE-STUDY.md and applicable
  product/storage/plugin/execution/security contracts.

This is desk research, not a runtime validation report. No library was installed or benchmarked;
no schema/migration, parser, query compiler, matcher, provider call or UI workflow was exercised.
Those outcomes belong to the owning acceptance gates. Version and license metadata can drift.

## 11. Handoff and schedule

- **Decisions needed next:** S01 validates the leading PostgreSQL access/migration candidate before persistent schemas, using existing evidence.
- **Safely deferred:** exact auth/session/hash and credential-encryption packages to G011/G014; API client to the first real vertical; HTTP transport/SDK to G009/G016; parser, analytics, retrieval, enrichment and plugin candidates to their existing or future bounded gates; agent orchestration to R15.
- **High-value reuse:** SQLAlchemy/Alembic instead of a custom migration layer; direct OOXML and established format readers with source locators; Arrow/Parquet streaming at ingestion boundaries; platform-built typed query AST compiled to native ClickHouse; deterministic candidate generation before probabilistic/model-assisted enrichment; accepted ArcadeDB native graph/search and G017/G016 shared authorities.
- **Material unresolved risks:** none newly blocking the early functional foundation. Before affected later capabilities, validate G019 migration behavior, G009/G011 identity/egress policy, G014 key recovery, G016 durable provider effects, R05 locators/parser behavior, R10 exact operations, R13 false-match rates, R07 compatibility and R15 recovery. Specialized parser/model weights and grammar licenses need separate review.
- **Schedule:** use docs/12-ROADMAP.md and CURRENT.md. This report is evidence and candidate guidance only; no independent goal activation.
