# Knowledge model and lifecycle

## Logical entities
| Entity | Identity / ownership | Semantics |
|---|---|---|
| Collection | UUID, PostgreSQL | security/sensitivity, namespace, configuration |
| KnowledgeUnit | UUID within collection | registered corpus contract, name, optional defaults and folder tree |
| Folder | UUID within KU | one parent, acyclic, no access grant semantics |
| Artifact | UUID within KU | user-visible logical material; stable across replacements |
| SourceObject | UUID, collection-local content hash | original bytes + media type/size/checksum, no mutable content |
| SourceRevision | UUID, artifact | immutable ordered source set and source metadata snapshot |
| Representation | UUID, source revision | immutable canonical extraction or interpretation generation; parser/config/version and dependencies |
| SearchGeneration | UUID, representation + index profile | immutable passages, embedding profiles and index entries |
| Publication | UUID, collection | validated immutable manifest; active selection in PostgreSQL |
| ContentNode | UUID, representation | structural item, stable within generation |
| SemanticEntity | UUID, collection | namespaced concept, source or inferred identity; no automatic merge |
| DataAsset | UUID, representation | logical analytical object, immutable physical generation and descriptor |
| Evidence | UUID, immutable source/representation | locator, preview, hash, resolution status |
| Relationship | UUID, endpoints + provenance | typed edge, lifecycle, origin, validation |
| ProcessingRecord | UUID | producer/version/config/input/output ids, method, execution result |

ArtifactRevision in user-facing API is a view of SourceRevision plus selected Representation, not a second mutable blob. Source correction creates SourceRevision; reparse unchanged bytes creates Representation; corrected logical extraction creates Representation; changed interpretation of a table may create semantic Representation referencing unchanged layout; rechunk/index change creates SearchGeneration only. Enrichment publishes edge generations independent of source revision; dependency check references precise representations. User metadata affecting semantics is versioned; purely organizational rename can change without rewriting evidence. Historical IDs never silently resolve to current objects.

## Organization versus structure
Collection root -> ORGANIZES -> KU -> optional folders -> artifact. Artifact -> HAS_SOURCE_REVISION -> source revision -> HAS_REPRESENTATION -> representation -> CONTAINS -> content nodes. CONTAINS means ordered structural ownership with ordinal, not ontology; prevent cycles, duplicate positions and incorrect parentage. A continuation table can have several physical fragments, not duplicate logical rows. REFERENCES, DESCRIBES, CORRESPONDS_TO, DERIVED_FROM, BROADER_THAN and other registered relation types are independent. Graph traversal can cross KUs inside one collection. No cross-collection persisted relations.

Physical graph uses stable UUID fields and namespaced type registry. Use ArcadeDB vertices where identity and graph adjacency matter, document records for descriptors/search passages when traversal is unnecessary, regular edges with properties. Do not use database RID as API identity. Adapter resolves UUIDs and validates uniqueness. Physical type hierarchy can use native single inheritance; capabilities are orthogonal validated interfaces, not arbitrary labels. Required common fields: object_id, registered_type/version, collection ownership implied and verified, representation/publication or organization identity, label, provenance, applicable capabilities. Standalone semantic entities can depend on multiple representations; no fake artifact owner required. All object variants must satisfy relevant schemas. Registered property names cannot override core fields.

## Relations
Keep relation class separate from origin (declared/extracted/inferred/observed/user-defined), method (parser/rule/statistical/model/human), validation (unreviewed/automatic/human-approved/rejected) and lifecycle (active/stale/superseded/withdrawn). Regular edge stores stable ID, predicate type, source/target UUIDs or native endpoints, producer, method, evidence refs, dependency refs, publication, timestamps. A processing/review record captures changes append-only; multiple independent assertions may be separate edges or evidence records; duplicate exact production is idempotent. Do not collapse opposing claims. Multi-input computation uses activity node; binary relationships do not require reification by default. Edge direction and cardinality declared per contract. Inferred relations are discoverable, labeled, never proof of identity. On replacement hide affected current edges at publication boundary, not just eventual enrichment. Index dependencies for invalidation; a revision ID alone is insufficient if representation changes.

## Evidence and coverage
Evidence is a typed locator against immutable source identity and optional representation coordinate. PDF page/bbox with coordinate convention, text span; DOCX OPC part + element path/table/row/cell with optional frozen render page/bbox; Markdown/code line and character offsets; JSON Pointer; XML namespace-aware path; CSV logical record + column (not raw newline); Parquet row ID and column plus mapping to source row group/ordinal; generated result query ID. Store locator version, source checksum, exact preview where permitted, provenance, resolution status. Source locator and extracted locator are distinct. An evidence packet can combine multiple origins. A claim requires relevant evidence but source existence does not prove truth. Do not cite generated summary as original. Coverage report records expected and retrieved counts, parser gaps, filters, limits and unknowns. Structural completeness is relative to validated structure, not the universe of meaning.

## Types and compatibility
Corpus contract defines accepted artifact contracts, required metadata, package constraints, discovery card, standard viewer capability and allowed operations. Plugin declares produced contracts, input roles and compatible KU type. Different parser/chunker settings permitted per artifact; common index profile constraints enforced. Required base capabilities: inspect metadata and provenance; content read/cite when applicable; ordered enumerate only if meaningful; data query only with valid descriptor. Contract registry validates manifests and schema evolution. Old canonical formats have readers or explicit migrators; removing plugin code must not remove base viewers/read/search. Unsupported specialized operation returns explicit unavailable. Namespaced extensions may add properties and relations, not change semantics of common contracts.
