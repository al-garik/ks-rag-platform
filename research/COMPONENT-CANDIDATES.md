# Component candidates — evidence to reuse at actual consumers

Initial desk research found the following candidates. These are not installed/verified runtime capabilities or commitments to every dependency. Use existing evidence and the smallest actual compatibility/quality proof; avoid a repeated general technology survey.

| Concern | Candidate / test |
|---|---|
| PostgreSQL access and migrations | SQLAlchemy Core async with asyncpg and Alembic; explicit SQL for critical transactions. Check versions, licensing, rollback and migration recovery. ORM only when justified. [SQLAlchemy async](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html), [Alembic async](https://alembic.sqlalchemy.org/en/latest/cookbook.html). |
| Identity | Opaque server-backed revocable sessions; vetted Argon2id hashing (argon2-cffi candidate); one-time hashed invitation/recovery tokens; process-wide rate limiting, CSRF/origin and actual revocation. |
| Credentials | Vetted authenticated encryption (cryptography candidate) with independent recoverable deployment trust anchor or approved external references; key recovery/rotation, write-only and redaction. |
| API/transport | FastAPI OpenAPI generated TypeScript client/types; one bounded Gateway-owned asynchronous transport with operation-specific adapters. Prove reusable LangChain provider integrations, selective LiteLLM SDK or narrower upstream SDK/HTTP as needed in S04.1b before schemas; internal retries cannot bypass effect identity/admission. See [model service research](MODEL-SERVICE-COMPONENTS.md). |
| DOCX/PDF | Compare native OOXML/python-docx where appropriate, PyMuPDF or other commercially compatible PDF parsing, Docling and licensed OCR candidates. Evaluate fidelity, source locators, structure, table spans/reading order, OCR coverage, resource footprint and licenses on actual fixtures. Docling extras/model downloads may be multi-GB; no dependency selected from desk evidence. |
| Data | Arrow/Parquet streaming, typed schema and exact ClickHouse operations; explicit source mapping, null/key/cardinality/precision. No arbitrary SQL or code execution. |
| Enrichment | Deterministic reference/key matching and schema/type blocking before statistical/model-assisted candidates; bounded budgets and evidence; no global identity merge. |
| Graph and search | Prefer actual verified ArcadeDB regular edges, native traversal and native exact/BM25/dense/sparse/fusion; full per-mode isolation and cross-store proof before production schema. See [graph engineering](../docs/10-ARCADEDB.md). |
| Retrieval improvement / evaluation | [Microsoft GraphRAG](https://github.com/microsoft/graphrag) community components / [BYOG](https://microsoft.github.io/graphrag/index/byog/) are optional reuse candidates for compatible graph projections, not the knowledge model or storage stack. GraphRAG Zero inspires proximity-based retrieval, not a committed dependency. [BenchmarkQED](https://github.com/microsoft/benchmark-qed) is an evaluation-only candidate; start with a small local evidence rubric and simple context selection. [Bounded comparison](../docs/10-ARCADEDB.md#bounded-retrieval-improvement-experiment); evaluate alternatives only on a measured gap. |
| Agent | Direct LangGraph leads staged R15; compare alternatives only on failed requirements. Keep platform authority and governed tool/model calls. |
| Frontend | Keep React/Vite/Mantine. Specialized grid/graph/reader choice on actual consumer, commercial-use license and accessibility evidence. |

[Technical evidence](TECHNICAL-EVIDENCE.md), [environment evidence](ENVIRONMENT-EVIDENCE.md) and [source references](REFERENCES.md) provide additional technical material. Current roadmap owns timing; no gate is passed by a candidate recommendation.
