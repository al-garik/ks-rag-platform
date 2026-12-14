# Product context

The platform is a universal, self-hosted environment for organizing, developing, investigating and using heterogeneous, structured and interconnected knowledge. A user should get value from an existing knowledge collection even when its original producer is no longer installed. [Foundation](../FOUNDATION.md) and [accepted decisions](DECISIONS.md) govern invariants; [product behavior](01-PRODUCT.md) owns actor and workflow detail.

## What users do

- **Organization and ingestion:** create collections, organize typed Knowledge Units (KUs), add supported artifacts or packages, inspect originals and structured representations, monitor real processing, review ambiguous extraction and see what is published. Core offers standard access directly, without requiring an agent.
- **Enrichment:** run compatible deterministic, statistical, model-assisted or human-assisted processing over existing knowledge, adding evidence-bearing relations or derived representations. A new compatible enricher does not require reingestion. Hypotheses carry review status; optional failure does not invalidate usable structural knowledge.
- **Utilization:** choose an appropriate application or agent, explicitly select authorized knowledge, investigate relationships, ask cited questions, enumerate or compute exact results where supported, inspect evidence and retain working results. An agent may be a chat or a specialized non-chat application. Working results are not authoritative published knowledge.

These are interconnected activities, not a compulsory pipeline, three menu sections or exclusive plugin categories. One package may contribute several capabilities; standalone and contextual entry points are both valid.

## Shared vocabulary

| Concept | Meaning |
|---|---|
| Collection | Authorization, sensitivity and knowledge organization boundary; current grants govern access. |
| KU | Typed functional corpus, accepting compatible ingestors and artifact contracts. Optional organizational folders; not an ingestion batch or security boundary. |
| Artifact / source revision | Stable contextual identity and immutable source versions. Collection-local physical deduplication must preserve separate contextual identities. |
| Representation / search generation | Versioned typed knowledge (structure, layouts, rows, etc.) and separate derived discovery records/indexes; compatibility is explicit. |
| Relationship / evidence | Typed assertion or structural link with origin, validation, dependencies and provenance; evidence resolves a precise retained version/location, not truth by itself. |
| Publication | Verified immutable sealed membership, selected atomically by PostgreSQL; old active data remains visible during replacement. |
| Working context / results | User-owned session, selected scope, work, files and memory with quotas and retention; not grants or published knowledge. |

See [knowledge model](02-KNOWLEDGE-MODEL.md), [storage](03-STORAGE.md), [structured representations](04-STRUCTURED-REPRESENTATIONS.md), [plugins](05-PLUGINS.md) and [Knowledge Access](06-KNOWLEDGE-ACCESS.md).

## Independent classification dimensions

A collection contains registered KUs, not a prescribed set of domain folders. A KU contract defines compatibility and allowed publication modes, not a file extension. An artifact has contextual identity, one or more immutable sources where applicable, and independently versioned representations. A representation contract describes the semantics and addressable structure of a particular form of knowledge; semantic entities and relationships may span artifacts. Capability declarations specify what can be inspected, enumerated, related, searched or computed. The platform resolves storage through adapters and does not infer a storage location or capability from the artifact's format or human-readable category.

## Core and extensions

Core owns identity/current authorization, knowledge identities and lifecycle, storage, typed relationships, publication, standard readers and discovery, exact operations, model/tool registry and gateway, admission, durable jobs, working spaces and shared UX. Extensions own specialized interpretation, processing, retrieval strategies and task-specific interaction through versioned contracts. Compatible producers and consumers depend on schemas, semantics, capabilities and versions, not producer identity. Retained canonical knowledge remains accessible through supported standard readers after producer removal; unavailable specialized readers are explicit. No direct storage credentials or arbitrary DDL for plugins.

PostgreSQL owns control, publication head, jobs and reservations; ArcadeDB owns per-collection graphs and native search; ClickHouse owns analytical values. Original bytes and large canonical payloads use the selected blob interface. Search, read, enumerate, traverse, compute and evidence resolution are distinct operations. No mandatory embedding on every object.

Platform admins manage users, invitations, teams, providers and grants, but do not implicitly read knowledge. Owner/Contributor/Viewer authority is collection-specific. Each protected operation checks current authorization; selected collections are queried independently. No persistent cross-collection graph or arbitrary joins. Confidential runtime processing uses approved local endpoints; Public classification permits policy-approved cloud processing, not public reading. Agents are read-only against authoritative knowledge; permitted changes use the publication path. See [execution](07-EXECUTION.md), [security](08-SECURITY-AGENTS.md), [agent runtime](19-AGENT-RUNTIME.md).

## How to build it

Deliver one real application with persistent authenticated work contexts, optional inspectors/companions, independently scoped tasks, background activity and role-aware navigation. A simple user need not manage multiple panels. A specialized extension owns its own composition. Use [UX](09-UX.md), [UI standard](13-UI-STANDARD.md) and [frontend architecture](ui/FRONTEND-ARCHITECTURE.md). Build the actual application. Owner approves meaningful working UI on the existing preview.

Start with real identity/account, administration and verified model services; research the actual heterogeneous graph, metadata, backing-store links and all search modes before production knowledge schemas. Deliver a published DOCX/PDF library with exact, BM25, dense, sparse, hybrid/fusion, reranking and bounded graph-assisted discovery, then a simple authorized evidence-bearing chat. Immediately follow with independent producers/enrichment and a bounded heterogeneous interoperability increment, not a mature generic chatbot or SDK. Design stable shared identities, versioned semantics, ownership and compatibility for heterogeneous artifacts; implement only the next verified capability. Validate shared contracts against independently chosen heterogeneous material with substantially different structures, addressing schemes, storage requirements and operations. Do not generalize by discarding types, or implement all formats to prove universality. Advanced enrichment, exact analytics, broad SDK and agent orchestration follow the first useful agent. See [roadmap](12-ROADMAP.md), [CURRENT](execution/CURRENT.md) and [gates](11-RESEARCH-ACCEPTANCE.md).
