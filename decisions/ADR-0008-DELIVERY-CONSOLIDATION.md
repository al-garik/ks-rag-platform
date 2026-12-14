# ADR-0008 — One product sequence, one accountable lead

Status: proposed for explicit owner approval. Base: `44d420414ce562b59663a66c642f66aaed0b9899`. This PR changes delivery and engineering conventions only; no implementation or runtime acceptance.

## Decision

1. Preserve G000–G002 evidence and ADR-0007's live-product/no-mock direction. Retire the separate execution scheduling of unstarted G005–G025; map their technical scope and acceptance into sequential S00–S14 in [roadmap](../docs/12-ROADMAP.md). Preserve original reference specifications and R/A gate IDs. Research belongs to its next real consumer. INDEX records outcomes; CURRENT records the only active task.
2. Keep early identity, administration and persistent model configuration. Finish admitted real provider verification early, after registry and durable execution, before collection/library implementation by default. This preserves the original owner requirement in ADR-0004. A missing required endpoint is a blocked operation; deterministic library work may proceed only with an explicit sequencing decision, not a waived gate. Scope early G009 policy decisions before their consumers; test real API/session, event, catalog/grant and egress paths at the stages that implement them. No fictional pre-implementation acceptance. Keep both collection namespaces, all G020 prerequisites, G006 per-mode isolation and G015/G017/G022/R15 gates. No storage-engine or security decision changes.
3. Keep React/TypeScript/Vite, FastAPI and Mantine; define explicit [frontend architecture](../docs/ui/FRONTEND-ARCHITECTURE.md) for a persistent authenticated SPA. Adopt dependencies only with actual feature consumers and validated compatibility/license. No standalone UI foundation or additional design goal.
4. Replace the 11-role default with one lead implementing and integrating the actual increment, five narrowly scoped optional or required review/test/research roles, and a short AGENTS.md. Sol medium is the proposed starting lead configuration, subject to local verification and measured task results. Preserve the existing provider and global configuration. Critical independent review and rendered owner/UX checks remain mandatory where applicable. No unsupported model substitution.
5. Keep detailed technical contracts authoritative; remove or quarantine rejected UI input, shorten duplicated onboarding and instructions. Historical Git commits and ADRs remain traceable, not active design inputs.

## Bounded tasks and remaining owner choices

The roadmap decomposes stages through MS2 into numbered, sequential tasks with provisional complexity and observable acceptance. Keep only the next task active. The first real UI checkpoint is S02.2; actual user administration and admitted verification follow. No repeated broad planning/review exercise or artificial UI gate.

The following are proposed, not accepted defaults. Resolve before the affected schema or behavior:

- S01.3: username/password login with optional contact email, no claim of mailbox verification; invitation link single-use/expiring, administrator preassigns platform role/team, optionally binds login identifier; manual delivery, no SMTP requirement. Opaque server-backed revocable sessions; owner-controlled recovery and admin-issued one-time recovery. Confirm identity normalization/uniqueness and actual recovery policy.
- S08: Markdown first for the complete pipeline, then another compatible document producer (DOCX candidate). Confirm whether the initial useful agent must already support another format; do not silently limit the product to Markdown.
- S09/MS2: exact and lexical first, then one verified compatible semantic profile if initial cross-language discovery is required (recommended given RU/EN goal). No forced embedding for all artifacts. Agree initial quality and language scope against independently labeled evidence; no unsupported retrieval claims.
- Immediately after MS2, S12 includes a narrow heterogeneous document/dataset vertical alongside independent enrichment and compatible producers. This advances one limited MS4 capability without postponing the product's typed/linked knowledge core behind a broad SDK. Full analytics/report/agent gates remain intact.
- S07/S08: Confidential default proposed; distinguish safe catalog and ordinary metadata; no sensitivity downgrade or arbitrary mutation until policy decided; confirm KU edit authority/default precedence at actual consumer. These choices do not block S00.

## Acceptance and consequences

Owner approval must explicitly authorize the sequencing and engineering-role changes. Until then do not activate S01 or modify application code. Local S00 verifies installed tooling/provider behavior, skills and browser access; connector access cannot prove local behavior. Subsequent tasks use only the next ordered outcome. A material change to technical prerequisites or invariants still needs evidence and owner decision. No prior gate is waived or marked passed. No claim that Vite, models or multi-agent orchestration caused the historical failures; the revised process is an evidence-seeking intervention.
