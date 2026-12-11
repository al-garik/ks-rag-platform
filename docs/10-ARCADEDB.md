# ArcadeDB engineering brief — mandatory reading before adapter work

Documentation reviewed 2026-12-11; do not infer installed capabilities from latest docs. Pin an actual released server version and client/driver protocol; record release notes, image digest, JVM memory settings, schema and exact executable queries. G000 desk research proposes testing 26.12.1 first. Confirm the release, compatibility and server/client pins in R01. The [technical evidence](../research/FOUNDING-TECHNICAL-EVIDENCE.md#arcadedb-and-d23) documents the basis and the upgrade boundary. Check security fixes and actual release availability. The previous PoC's defects may have been fixed; reproduce them rather than assuming old failures or current success.

## Native capability map
| Capability | Intended use | Required probe |
|---|---|---|
| Database boundary | separate collection DB, schema/indexes/WAL/security | create/drop/open/backup many DBs, no cross access |
| Vertex/document/edge types | adjacency vs non-traversed payloads | base/subtype query and schema constraints |
| Single inheritance | polymorphic base contracts | schema/index inheritance, adding subtype with existing records |
| Regular edges | properties, stable platform relation IDs, dependencies | create/read/traverse/update/delete, inverse adjacency, uniqueness |
| Lightweight edges | only if no properties/identity required | not default, incompatible with required provenance |
| Native adjacency / SQL MATCH / traversal | ordered containment, typed bounded graph walk | direction, cycles, depth, filtering both endpoints, paging |
| LSM indexes / suitable hash indexes | exact UUIDs, identifiers, dependency keys | uniqueness, composite lookup, migration/rebuild |
| FULL_TEXT (Lucene BM25) | RU/EN lexical search, configurable analyzer/boosts | analyzer actual behavior, score stability, scope filters, multilingual |
| LSM_VECTOR HNSW | dense vectors | dimensions, metric, efSearch/recall, filter and crash recovery |
| LSM_SPARSE_VECTOR | learned sparse vectors | vocabulary/index dimensions, sparseNeighbors, durability/replay |
| vector.fuse | native RRF/DBSF/LINEAR fusion | dense+sparse+BM25 via actual supported query API, budgets and scores |
| vector.rerank / native utilities | only if semantics match needed rerank | do not confuse vector similarity rescoring with external cross-encoder |
| Schema introspection | discover actual properties/index options | schema:types / schema:indexes, migrations and config fingerprint |
| Transactions / backup / restore | per-DB consistency | restart, commit ack loss, rollback, restore and index integrity |
| HTTP/gRPC/batch APIs | choose supported adapter path | parameter binding, cursor, transactions, error shape, partial batch commits |

Current docs describe `vector.neighbors`, `vector.sparseNeighbors`, `vector.fuse` and `SEARCH_INDEX`; direct FULL_TEXT source in fuse is documented since 26.11.1. SQL vector function filter may accept RID whitelist; HTTP/gRPC predicates may apply to bounded candidate window. These are not interchangeable promises of true prefilter. Inspect actual query plans and response truncation. Full-text RID conditions before record load do not necessarily isolate BM25 statistics. Native hybrid HTTP endpoint may support a narrower combination of legs than SQL fusion. No assumption that engine generates embeddings. Test RU analyzer names/options on pinned release, not copied Lucene examples. Rebuild invalidates held index objects in newer release; refresh handles and verify counts after rebuild. Documented sparse posting-log recovery improvements are motivation for crash tests, not evidence of our safety. Native graph traversal should not be replaced by fetching every edge into application memory. Use EXPLAIN/profiling where supported, bounded response and query time. Register schema via platform, parameterize values, quote/allowlist generated names, no untrusted raw DDL.

## Mandatory publication/search experiments
Create published corpus A with labeled exact/BM25/dense/sparse results; stage B with many high-scoring near-duplicates and hidden identifiers; replace A1, cancel B, crash/restart. Compare top-k against active-only reference indexes, measure recall, hidden ID leakage, BM25 score changes, candidate count and latency. Test exact, FTS, dense, sparse, native fusion separately and together with filters on active generations and KU scope. Exclude stale relations and hidden endpoints during traversal. Check index creation after initial data, rebuild/drop/recreate, profile change, transaction rollback, bulk write partial failure, restore and repeated import. Explore verified native behavior on the pin before choosing an index topology. Compare candidates by measured correctness and cost under R02 and D34. No post-filtered top-k labeled complete. For ANN report measured recall, not exactness; if hidden data influences approximate ranking beyond accepted baseline, gate native path. Use small exact cosine oracle and lexical active-only reference. Record version-specific feature matrix and query snippets in repo. Prefer native capabilities if they pass; adapter fallback only for specific failed requirement. Do not add a separate vector/FTS store by default.

## Operational probes
Many DBs on modest host, idle memory, file handles, per-DB limits, per-collection backups, index disk growth, concurrent read/write and bulk relation writes. Test source deletion and no dangling active links, UUID stability across restore/rebuild, query cancel/timeouts, least privilege database accounts, denied collection. Verify actual readiness with query, disk and index health, not container status alone. Keep WAL durability enabled as appropriate; no performance shortcut sacrificing required consistency. Sources linked in research/REFERENCES.md.
