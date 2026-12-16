# S03.1 — Self-service profiles, user administration and Workbench correction (active)

Activated by the owner from clean `main` at `80d4fa7ec2a8cdc923522791766b4fc4022e3514` (S02.3 accepted). Work proceeds in order: persistent self-service profile in the Workbench, then Admin Users list/detail, role/state commands, session revocation and target audit. See [execution record](S03.1-USERS.md).

Checkpoint 4a is owner-accepted. S03.1 remains active and has not received final acceptance. S03.2 (Teams) and S03.3 (invitation/recovery administration) remain inactive.

2026-12-15 resume: the blocking Admin Users browser failure was diagnosed and fixed (modal portal containing-block defect), plus E2E login-throttle handling and a dark-mode avatar contrast fix. Full browser E2E passed twice and integration passed 180 tests; the managed preview is healthy. The owner directed single-session completion without subagents, so no new independent UX/Principal review was run. At that point owner preview inspection and acceptance were still outstanding. See the [execution record](S03.1-USERS.md#resume--2026-12-15-primary-codex-session).

## Owner-directed continuation — Workbench design correction (2026-12-15)

Functional checkpoints 1–2 are delivered on main at `b8f61e09de5d5a13e45048ead62b78386885fe77`; owner feedback rejected the fixed, page-like visual/interaction direction, not the working identity services. Keep S03.1 active and unaccepted. D53 and the revised [UI standard](../13-UI-STANDARD.md), [Workbench patterns](../ui/WORKBENCH-PATTERNS.md), [frontend architecture](../ui/FRONTEND-ARCHITECTURE.md) and [UI acceptance](UI-ACCEPTANCE.md) govern remaining work.

Checkpoint 4a implemented locally on `main` at `6815c1dbb00b331b2a655c84c002013bf5107206`: shared shell, layout controls, theme, overlays, help and feedback with actual Users list/detail. Applicable W01–W07 passed in the isolated browser suite; build, 4 configuration checks and 180 integration tests passed. See the [4a record](S03.1-USERS.md#checkpoint-4a--live-workbench-and-users-exemplar) for scope, matrix, evidence and limitations. The initial push was authorized for external review only; it preceded the owner approval below.

The PR #4 reassessment supersedes the initial custom split: CSS/React chrome and ordinary feature UI, `react-resizable-panels` for the two actual splits, independent shell and Users preferences, and no global docking engine. [Principal consultation, roadmap fit and verification](S03.1-USERS.md#4a-layout-architecture-reassessment--pr-4). Revised implementation `eb2d58d540e01b2217093c15688b815a7fd0b280`; full browser regression and 180 integration tests passed at `35d9adc78b33316250502c9da92650dbbce230cc`. Static Quality review is not rendered UX acceptance.

**Checkpoint 4a accepted by the owner on 2026-12-15.** The approval covers the hybrid layout architecture and general visual direction of the shared Workbench foundation, with actual Users as the exemplar, at [PR #4](https://github.com/al-garik/ks-rag-platform/pull/4) head `b11277d007add14ae94f9c1fea16580c4dbeb0ce`. See the [acceptance record](S03.1-USERS.md#owner-acceptance-of-checkpoint-4a). This approval covers 4a only; it is not final acceptance of S03.1.

**Checkpoint 4b implemented** at `27db9551de472807f6ec0a6185e633eac6c67d4a`. The existing account-entry, Account/Profile, Security, Preferences and Admin Users workflows now use the accepted Workbench system. See [checkpoint 4b](S03.1-USERS.md#checkpoint-4b--product-wide-application-of-the-accepted-workbench) and [checkpoint 5 evidence](S03.1-USERS.md#checkpoint-5--engineering-and-independent-review-evidence-owner-decision-pending): W01–W08 engineering verification and the independent review portions of W09 are complete in their recorded scopes.

**Stop for final owner inspection.** S03.1 remains active and unaccepted. W09 final owner acceptance is pending. Do not activate S03.2.

## S02.3 — Accepted predecessor

The owner accepted S02.3 on 2026-12-15 after verifying password change and two-browser session behavior. Integrated implementation: `71036f9de8bea2b1ee05650dd0ea33c0dea618c6`. See the [execution record](S02.3-ACCOUNT-ENTRY.md) and [INDEX](INDEX.md).

## S02.2 — Accepted predecessor

The owner accepted the live Workbench on 2026-12-14; implementation integrated at `391fa7a37ca00b1cd0db815af378c93d275a086c`. See the [execution record](S02.2-WORKBENCH.md), [pre-S02.3 follow-ups](PRE-S02.3-FOLLOW-UPS.md) and [INDEX](INDEX.md).

## S02.1 — Secure identity service (accepted predecessor)

The owner accepted S02.1 on 2026-12-14 at reviewed implementation commit `77df5fa185c7222c88db402dae0c02b35b739973`. See the [acceptance record and integration scope](S02.1-IDENTITY-REVIEW-HANDOFF.md#owner-acceptance-and-integration) and [INDEX](INDEX.md).

- **Accepted:** Installation-local bootstrap, canonical accounts and team-membership persistence, Argon2id credentials, sign-in/sign-out, revocable sessions, CSRF activity and password freshness rotation. The [D51 owner amendment](../../decisions/ADR-0051-identity-credentials-and-account-entry.md#passwords) removed password screening; historical research is not a product requirement.
- **Verified evidence:** Final lead run: 132 integration and 3 E2E smoke tests passed. The focused run including the suspended-send regression passed 69 tests. Independent Quality and Principal follow-ups found no blocking defect in their reviewed corrections. The forward migration preserved the existing development installation; the development schema at S02.1 acceptance was `s021_clock`, with identity disabled by default.
- S02.3, production release and restore reconciliation remain outside the accepted S02.1 scope.

## S01.3 — Accepted predecessor

**S01.3 complete with owner approval on 2026-12-14; integrated upstream at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`. Owner-approved completion on 2026-12-14 after Quality Engineer and Principal Reviewer role passes in the primary session; owner accepted this same-session substitution for the separate independent-review gate. These passes were not independent attestations. This is retained predecessor evidence, not the current task.** The original owner accepted the reconstruction, portability corrections, external-review resolutions and S01.3 direction. Accepted predecessor: S01.2 (`fd708ca878b99abcf87190b602d5455506e6a8d9`); reviewed fork baseline: `b80bd9c10b85a35282117c2697711f2e1ba0a42f`.

## Historical S01.3 delivery state

- Current policy: [ADR-0051](../../decisions/ADR-0051-identity-credentials-and-account-entry.md), [ADR-0052](../../decisions/ADR-0052-browser-session-and-current-authority.md) and the [owner policy summary](S01.3-OWNER-DECISIONS.md). No identity schema, migration, route, UI or product provider traffic was added by this research.
- Evidence: [reconstruction](CLEAN-MACHINE-RECONSTRUCTION.md), [S01.3 execution record and external review](S01.3-EXTERNAL-REVIEW.md), [primitive results](../../research/S01.3-IDENTITY-PRIMITIVES.md) and [R14 denial matrix](S01.3-R14-DENIAL-MATRIX.md). No actual R14 consumer or full R14 acceptance is claimed.
- The owner accepted the Quality Engineer and Principal Reviewer role passes performed in this session as a substitution for separate independent reviews; this is not represented as an independent attestation. The one Quality review evidence gap (case-distinct login keys were lowercased before concurrent inserts) was corrected; the six focused PostgreSQL probes passed again. Upstream integration is complete at `1cd6429dfd8b1695d9b315fbeaa92eafc5a7039c`. See the [activation brief](S01.3-IDENTITY-REVIEW-HANDOFF.md#s021-activation-brief).
- S01.3 left hashing capacity and abuse verification to S02.1; the measured S02.1 reference profile does not establish a general production capacity guarantee. The historical subset is superseded. Administrator self-grant remains open at S07.11 before collection grant implementation; identity must encode neither outcome. Preserve all [consumer obligations](PLATFORM-ACCEPTANCE.md#s013-and-s061--early-r14-authorization-and-egress-research), including later R14/A13 restore reconciliation.

## Predeclared checks before execution

Historical research criteria retained for reproducibility; these do not activate any task.

- **Password primitive:** a current compatible licensed Argon2id distribution installs on 3.12.16; correct password verifies, wrong password and malformed record fail, different salts yield different PHC strings, and a weaker PHC profile is flagged for upgrade. Benchmark RFC 9106's second recommendation (64 MiB, t=3, p=4, salt 16 B, tag 32 B): 12 steady-state verifies, then 12 verifies under four fixed simultaneous callers. Screening PASS if sequential p95 ≤ 500 ms, concurrent p95 ≤ 1 s, process peak RSS < 384 MiB. This is a candidate screening envelope, not a production SLA; if exceeded, report and do not adopt unmeasured fallback. Verify Unicode/space preservation under the proposed password rule in synthetic examples.
- **Identifiers and bearer primitives:** pass a fixed allow/deny/collision table for the proposed login grammar; reject non-ASCII before folding and fail on ambiguous inputs. Generate 10,000 synthetic 32-byte tokens via the OS-backed standard library, check canonical format, round trip and no sample duplicates; verify distinct hashes for each purpose and match/non-match checks. This is correctness smoke evidence, not proof of entropy. Emit only counts/measurements, never token or password material.
- **PostgreSQL primitive:** in a disposable managed fixture, prove deterministic unique canonical keys under `C` collation, then order two independent conditional claims with a documented blocked waiter: first commit means the second claims zero, first rollback means the second claims one, and expiry while waiting rejects using a current DB clock after locking. No feature tables/migrations. Failure to observe a real wait or expected commit state is FAIL.
- **Browser/authorization:** standards and framework inspection only at this stage for cookies, CSRF, origin, redactable transport, rate limits and authorization. Bootstrap/invitation product atomicity, live browser policy, session authority, SSE, catalog/grants and egress must be demonstrated by the respective product consumers, not by a substitute app.

### External review follow-up — additional primitive criteria

- **Compose ownership:** a real filesystem symlink retargeted from A to B must not let B invoke a Compose operation on A's recorded labels. Accept only the exact physical directory, project and ordered files. Verify legitimate launcher recreation from a symlink without deleting paired volumes or credentials.
- **Bearer negatives:** independently enumerated invalid lengths, alphabet, padding, noncanonical pad bits and whitespace must all be rejected before lookup. Compare every issuer/verifier purpose pair using the same raw synthetic value: same purpose only. Random samples continue to be smoke evidence, not proof of entropy.
- **PHC admission:** one real approved record is admitted; malformed shape, unsupported algorithm/version/cost, oversized input and invalid salt/tag encoding must not reach the native verifier (test with a dispatch spy; never call native code on a deliberately excessive record).
- **Canonical-key race:** two independent connections insert differently cased versions of the same key. Prove a blocked index wait; after commit the waiter gets SQLSTATE 23505 and only the first row remains; after rollback only the waiter row remains. This is separate from row-claim locking.
- **Local blocklist (historical, superseded):** exercise a representative publisher SHA-1 subset only with fixed dataset prefixes independent of passwords. Match the retained-count oracle from a separate text pass, retrieve one retained and reject one below-threshold entry, reject malformed/missing sources, check NFC-equivalent synthetic values and bounded local lookup. Three shards, 2,000 lookups, p95 ≤ 10 ms locally; no inference about full corpus coverage, production indexing time or latency. No password-derived value sent to a network service.
