# ADR-0008 — One product sequence, one accountable lead

Status: proposed for explicit owner approval. Base: `44d420414ce562b59663a66c642f66aaed0b9899`. This PR changes delivery and engineering conventions only; no implementation or runtime acceptance.

## Decision

1. Preserve G000–G002 evidence and ADR-0007's live-product/no-mock direction. Retire the separate execution scheduling of unstarted G005–G025; map their technical scope and acceptance into sequential S00–S14 in [roadmap](../docs/12-ROADMAP.md). Preserve original reference specifications and R/A gate IDs. Research belongs to its next real consumer. INDEX records outcomes; CURRENT records the only active task.
2. Keep early identity, administration and persistent model configuration. Schedule full admitted provider verification after deterministic document library, before any agent inference. This supersedes the earlier order in ADR-0004/0006; all foundation exit, provider, security and correctness evidence remains required. Keep both collection namespaces, all G020 prerequisites, G006 per-mode isolation and G015/G017/G022/R15 gates. No storage-engine or security decision changes.
3. Keep React/TypeScript/Vite, FastAPI and Mantine; define explicit [frontend architecture](../docs/ui/FRONTEND-ARCHITECTURE.md) for a persistent authenticated SPA. Adopt dependencies only with actual feature consumers and validated compatibility/license. No standalone UI foundation or additional design goal.
4. Replace the 11-role default with one lead implementing and integrating the actual increment, five narrowly scoped optional or required review/test/research roles, and a short AGENTS.md. Sol medium is the proposed starting lead configuration, subject to local verification and measured task results. Preserve the existing provider and global configuration. Critical independent review and rendered owner/UX checks remain mandatory where applicable. No unsupported model substitution.
5. Keep detailed technical contracts authoritative; remove or quarantine rejected UI input, shorten duplicated onboarding and instructions. Historical Git commits and ADRs remain traceable, not active design inputs.

## Acceptance and consequences

Owner approval must explicitly authorize the sequencing and engineering-role changes. Until then do not activate S01 or modify application code. Local S00 verifies installed tooling/provider behavior, skills and browser access; connector access cannot prove local behavior. Subsequent tasks use only the next ordered outcome. A material change to technical prerequisites or invariants still needs evidence and owner decision. No prior gate is waived or marked passed. No claim that Vite, models or multi-agent orchestration caused the historical failures; the revised process is an evidence-seeking intervention.
