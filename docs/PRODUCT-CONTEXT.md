# Product context for engineering

This orientation explains the product and points to its contracts. [FOUNDATION](../FOUNDATION.md), the [decision ledger and linked ADRs](DECISIONS.md), and the applicable domain documents govern requirements and architecture. Later accepted decisions take precedence within their scope. The [execution ledger](execution/INDEX.md) records implementation and verified behavior.

## What users come here to do

The self-hosted platform lets people create, organize, discover, investigate and use heterogeneous, structured and interconnected knowledge. A simple journey is to ingest documents, relate them, then ask complex questions through chat. A more advanced journey uses a specialized agent to investigate many linked artifacts, run exact operations, inspect conflicting evidence and preserve results for later work. Clinical research is an initial application and validation domain. Corporate research and other domains can use their own formats and concepts.

People create collections, add materials, see what is published and usable, and search across sources they may never have seen. They can open originals and supported representations, follow evidence and relationships, improve knowledge with extensions, review uncertain processing, monitor background work, choose an agent for the task, and find earlier working results. Use task vocabulary in ordinary workflows. Expose store names, reservation details and generation identifiers where technical users need them. [Product requirements](01-PRODUCT.md) · [UX](09-UX.md)

## How knowledge fits together

| Concept | Meaning |
|---|---|
| Collection | Knowledge library and authorization/sensitivity boundary. Explicit selection and current access govern operations within it. |
| Knowledge Unit (KU) | Typed functional corpus within a collection. Compatible ingestors can publish into it. Folders provide optional organization. Imports and their processing jobs have separate identities. |
| Source artifact and revision | An artifact has source identity within the accepted collection/KU context. Immutable revisions preserve exact bytes and lineage. Identical bytes can share physical storage within the same collection where allowed while retaining distinct contextual identities and citations. |
| Representation and search generation | A revision can support different derived representations, such as document chunks, structured layout or typed rows. Index/search generations have compatibility and visibility rules of their own and accelerate specific discovery operations. |
| Structured knowledge and analytical assets | Typed entities, records and relations support inspection and traversal. Typed data assets support exact scoped enumerate, filter and compute operations through the Data API. |
| Relationship and evidence | A relation can be a proposed hypothesis, with evidence, provenance and review status. Evidence resolves a versioned location where retained. Claim verification is a separate judgment. |
| Processing and publication | Processing prepares outputs. Verified and sealed membership becomes visible through the PostgreSQL publication head. Replacement preparation preserves currently published compatible knowledge. |
| Working results | User-owned session state, memory, working files and outputs are bounded by access, quotas and retention. Agents have read-only access to authoritative collection knowledge under platform policy. |

[Knowledge model](02-KNOWLEDGE-MODEL.md) · [Storage](03-STORAGE.md) · [Report tables](04-REPORT-TABLES.md) · [Knowledge Access](06-KNOWLEDGE-ACCESS.md)

## Core and plugin responsibilities

Core owns identity and current authorization, collections/KUs, source and representation lifecycle, publication and visibility, standard discovery and inspection, standard readers and Knowledge Access, evidence and provenance, model/tool configuration, Gateway and resource admission, durable execution, working files, and shared navigation, styling and domain-aware components. Retained, authorized published canonical knowledge remains accessible via supported readers when the producer is disabled, unavailable, uninstalled, replaced or upgraded. Specialized operations and proprietary representations depend on their supported readers or plugins. Preserve versioning, migration, provenance and retention contracts.

Ingestion plugins define transformations of supported materials into usable, source-backed knowledge. Enrichment plugins independently extend, connect or interpret knowledge, including within a single artifact. Agent plugins define specialized tasks, interactions, configuration and results. Plugins may contribute workspaces, viewers, contextual actions, review interfaces, forms, wizards or preferences as appropriate. For example, an investigation agent might present a calculation form and evidence table, and a simple agent might need zero personal settings. A package, application, contributed capability and entry point are distinct. Core gateways and policies govern security, storage, execution and publication for each extension. [Plugins](05-PLUGINS.md) · [Agent runtime](19-AGENT-RUNTIME.md) · [ADR-0003](../decisions/ADR-0003-G003-UI-RESEARCH-CLOSURE.md)

## Invariants to carry into assignments

- Check current authorization server-side on each protected operation and delivery. Platform administration confers no implicit content-read grant. Selected collections are queried independently. No persistent cross-collection graph, federation or arbitrary cross-collection join. Confidential processing uses approved local endpoints. Public classification permits policy-approved cloud processing while access controls still apply. [Security](08-SECURITY-AGENTS.md) · [Product requirements](01-PRODUCT.md)
- Preserve source and evidence identity, immutable sealed publication, compatibility and dependency membership, and active knowledge during replacement. Retained historical evidence resolves to the cited revision or generation. Authorized removal yields an honest tombstone. Optional enrichment stays distinct from structural publication requirements. [Storage](03-STORAGE.md) · [Knowledge model](02-KNOWLEDGE-MODEL.md) · [ADR-0001](../decisions/ADR-0001-G000-OWNER-DECISION.md)
- Keep semantic retrieval distinct from exact typed operations, including their scope and coverage. Respect plugin versioning and standard-reader fallback. Uploaded programs are non-executable data. [Knowledge Access](06-KNOWLEDGE-ACCESS.md) · [Plugins](05-PLUGINS.md) · [Security](08-SECURITY-AGENTS.md)
- Use the shared Gateway for model calls. Admission applies across workloads, aliases and revisions. Uncertain provider effects retain capacity pending confirmed termination or verified, audited reset. Durable work and replay must survive failure and reapply current authorization. [Execution](07-EXECUTION.md) · [ADR-0001](../decisions/ADR-0001-G000-OWNER-DECISION.md)
- Keep credentials outside model context and use trusted local loading. Private corpus and derivatives stay protected under the authorized engineering scope. Confidential product runtime processing remains local-only. [Endpoint policy](16-TEST-ENDPOINTS.md) · [Private corpus](18-PRIVATE-TEST-CORPUS.md)

## G003 lessons for delivery

Start with the user's objective and the real knowledge and service contracts. Treat collections as libraries, KUs as typed corpora, and imports as work. Preserve direct standard access when a producer disappears. Administrative access, semantic retrieval, and resolved citations answer different questions from content authorization, exact computation, and factual correctness. A document manager, generic chatbot, plugin launcher, vector-store console or fixed clinical UI would each reduce the product to one of its entry points. Choose task-specific layouts. Universal chat, universal import wizards and obligatory backend concepts led away from actual workflows. Passing implementation tests can verify the wrong experience.

Use real vertical slices and review product intent before consequential implementation. Historical component evidence supports a starting direction. Rendered mock acceptance and production acceptance are separate gates, and comprehensive mock work is closed. [G003 closure](execution/reviews/G003/CLOSURE.md) · [Delivery workflow](14-DELIVERY-WORKFLOW.md)

Accepted behavior and architectural decisions live in the founding contracts and ADRs. Queue/wakeup choices, some publication mechanisms, the orchestration engine and specialized viewer packages remain subject to their evidence gates. Deferred research has owning workstreams in the G003 map. Look up delivered behavior and current blockers in the execution ledger. [Decisions](DECISIONS.md) · [Research](11-RESEARCH-ACCEPTANCE.md) · [Execution ledger](execution/INDEX.md)
