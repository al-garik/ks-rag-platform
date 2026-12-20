# S04-R0 — Active: audit, live baseline and design contract

Only [S04-R0](S04-R-RECOVERY-PLAN.md#r0--audit-live-baseline-and-design-contract) is active. S04.5d is stopped, not accepted; S04.6 and later are frozen. The following records are historical, not instructions to resume. Owner authorization and recovery requirements are in the S04-R plan.

# S04.5d — Endpoint workflow corrected; live recheck and owner review pending

The owner accepted the current controlled Endpoint-to-chat checkpoint and the save-without-embedding-internals correction as the baseline, requested the remaining UI flow changes, and authorized committing and pushing this checkpoint. **S04.5d is not complete.** Resume S04.5d only using the [continuation prompt](S04.5d-CONTINUATION.md), the [execution record](S04.5d-ADMIN-VERIFICATION.md), and the [registry contract](S04-REGISTRY-CONTRACT.md#s045d--real-administrator-verification-first-live-vertical). Do not start S04.6a.

The owner authorizes real implementation and acceptance probes against the development product endpoints already entered in the managed app, including the first VPN-local LiteLLM route and any of the three named direct TEI services already saved. Use actual saved records, recheck current revisions and route eligibility, and use the permanent Gateway after preflight; no separate approval dialogue for ordinary implementation steps. Cloud routes are outside this authorization. Initial owner LiteLLM connection and discovery passed; both initial basic-chat attempts completed without visible text. The [endpoint workflow and diagnostics correction](S04.5d-ADMIN-VERIFICATION.md#owner-correction--stay-on-the-endpoint-and-test-what-it-claims) keeps adding and testing a model on its endpoint, uses a finite chat budget, verifies declared features independently, and exposes separately fenced TEI metadata and embedding-shape observations. Exact current approvals exist for the three saved named TEI endpoints. The updated probes are not yet exercised live; the latest full browser rerun was not green, and explicit activation and rendered owner acceptance remain open. No live provider capability or embedding space conclusion from the controlled evidence.

Owner correction: [Gateway admission is scoped to configured endpoints and pools](S04.5d-ADMIN-VERIFICATION.md#owner-correction--capacity-follows-the-configured-resources). The historical Qwen model-list attempt still requires exact upstream cessation before its own reservation can be reconciled; unrelated routes must not wait for that recovery. No blind resend, erasure or cap increase. Confirmed live LiteLLM connection/discovery are historical; revised chat, typed TEI and native reranking still need real results.

# S04.5c — Complete and owner-accepted

The owner accepted S04.5c and authorized pushing it to `upstream/main`. The permanent administrator Model Gateway is integrated at `f16a0c2c17697c935313f5def420669e56543457`. Independent Quality and mandatory Principal passed. Post-commit managed regression: 49 passed; isolated egress, adapter and backend checks: 184 passed. The managed preview is healthy and its registry, approvals and gateway operations are empty. See the [bounded matrix, commands and limitations](S04.5c-MODEL-GATEWAY.md). No live provider use in S04.5c. S04.5d was subsequently activated above.

In a fresh primary session for S04.5d only, use the [S04.5d implementation order](S04-REGISTRY-CONTRACT.md#s045d--real-administrator-verification-first-live-vertical) and [live preflight and Workbench checks](PLATFORM-ACCEPTANCE.md#s045d--administrator-verification-and-first-real-live-vertical). Prove the existing-inspector workflow in isolation first; make eligibility and durable outcome recovery visible, and agree on exact-attempt recovery before first live traffic. These are S04.5d obligations, not a change to the completed synthetic Gateway evidence or blanket authorization to contact live providers.

# S04.5b — Complete and owner-accepted

The owner marked the bounded R09 proof complete and authorized committing and pushing it to `upstream/main`. The proof is integrated at `684ca1fade1eb352c8e76554ed5e7918fe66a530`. The post-commit managed matrix passed (23 cases), and independent Quality and mandatory Principal passed. See the [acceptance matrix, exact commands, and limitations](S04.5b-ADMISSION-PROOF.md). The LAN preview remained healthy with zero saved models, endpoints, or bindings.

**S04.5c was subsequently activated above.** See [the permanent Model Gateway for administrator effects](PLATFORM-ACCEPTANCE.md#s045c--shared-model-gateway-for-admitted-provider-effects) and follow the [registry scope](S04-REGISTRY-CONTRACT.md#s045c--permanent-model-gateway-administrator-effects). Use controlled providers only; no owner endpoint traffic or live Test/Discover. Stop before S04.5d.

# S04.5a — Owner-accepted, including approved local HTTP correction

The original controlled egress proof is integrated at `68ed6db6c5a3c0ee42ff18e1305479a10e12cf76`, and the endpoint-first setup correction is at `4bd8bf222a37118a6aee1df46ad20f10a45e0bc7`. The owner approved completion and push of the [keyed local HTTP correction](S04.5a-CONTROLLED-EGRESS.md#owner-correction--api-keys-over-approved-local-http), integrated at `995a2c0ed4c845faac281ff067c29b85466b39b1`. Independently approved local LAN/VPN routes may use HTTP with a key; external HTTPS and exact credential audience, address scope, local-only forwarding, and current fences remain enforced. This is not authorization for owner endpoint traffic.

# S04.4 — Complete and owner-accepted

The owner accepted S04.4 and authorized committing and pushing it to `upstream/main`. The server-only direct binding resolver is integrated at `8eba8c145453d3ead5a76745d017966fc07e5bf7`. Independent Quality and Principal reviews passed; the final scoped PostgreSQL rerun passed, including all three failures from the earlier full run. See [verification and limitations](S04.4-DIRECT-RESOLUTION.md#verification-and-integration). At handoff the LAN preview was healthy with its saved models and endpoints still empty. S04.5a was subsequently activated above.

# S04.3 — Complete and owner-accepted

The owner accepted the configuration-only step, with the expectation that UI and logic may need correction during actual model entry and live testing. The endpoint-first correction is integrated on local `main` at `b0fe943692cf3aefaa3d5728df3380f290eec00f`, with the post-save list fix at `27a8be557665780f33ba61e98d4d9fffa71b6631`. At the owner's request the managed LAN preview's model and endpoint records were cleared. See [final acceptance and reset verification](S04.3-MODEL-BINDINGS.md#owner-acceptance-and-preview-reset). S04.4 was subsequently activated and implemented above.

# S04.2b — Complete and owner-accepted

The owner accepted S04.2b after clarifying the end-of-S04 administrator workflow. Integrated on local `main` through `8adc6e36d6a0a55d21ab795d9318e4d53382bdc4`. See [final acceptance and verification](S04.2b-ENDPOINTS.md#final-owner-acceptance). S04.3 was subsequently activated above. No push authorized.

# S04.2a — Complete and owner-accepted

The owner explicitly accepted the capacity pool configuration and layout follow-up. Implementation `7cd3d17`; layout and visual standards `3dd14b1`. See [verification and acceptance](S04.2a-CAPACITY-POOLS.md#final-owner-acceptance). S04.2b was subsequently activated above.

# S04.1b — Complete and owner-accepted

The owner accepted the [bounded adapter proof](S04.1b-ADAPTER-PROOF.md#owner-lan-and-existing-litellm-routes) on 2026-12-18, conditional on readiness for existing local LiteLLM routes and direct LAN endpoints without keys. The explicit no-key proof is integrated locally at `b0f92c7583849f1b187bf86b86056fd205d71349`; independent Quality passed. The owner endpoints and permanent egress/admission remain unverified. No registry, app wiring, UI or Gateway was added.

# S04.1 — Complete and owner-accepted

The owner accepted S04.1 on 2026-12-18. The credential custody proof is integrated on `main` at `a74af701719434fc7727d1f33e6bfed388ffa9bf`. The required S03.3 baseline browser regression passed before changes. The independent Principal review passed the decision, and the independent Quality rerun passed the corrected managed proof. See the [execution evidence and owner acceptance](S04.1-CREDENTIAL-CUSTODY.md) and [ADR-0053](../../decisions/ADR-0053-provider-credential-custody.md). No registry, app runtime wiring, UI or provider traffic was added. S04.1b was next and has since been explicitly activated above.

# S03.3 — Invitations and recovery administration complete and owner-accepted

The owner accepted the S03.3 UI on 2026-12-18 after the feedback follow-up at `6302ce9`. See [final acceptance and verification](S03.3-INVITATIONS.md#final-owner-acceptance-and-integration). S04.1 was next in roadmap order. Follow the [S04 registry contract](S04-REGISTRY-CONTRACT.md) and revised [roadmap](../12-ROADMAP.md): S04.1b adapter proof precedes configuration schemas; S04.5a–d establish the permanent egress/admission/Gateway and live admin verification before profiles/import and S05. All subsequent tasks remain inactive. S06.2 finishes MS0. Prior task IDs in historical records refer to their then-current scope; see the registry contract crosswalk. The one required S03.3 baseline browser regression passed before S04.1 changes.

## S03.2 — Teams complete and owner-accepted

The owner accepted S03.2 on 2026-12-18. Integrated delivery: `785e669353e0251d344c77cf6283703550520712` on `main`. See [final acceptance and verification](S03.2-TEAMS.md#final-owner-acceptance-and-integration). The next ordered task is S03.3 (Invitations and recovery administration), now complete above.

## S03.1 — Complete and owner-accepted

On 2026-12-17 the owner inspected the integrated application and accepted S03.1, including checkpoints 4a and 4b and the final Workbench UI. The accepted scope includes self-service profiles, Admin Users and the Workbench correction across existing account-entry and settings workflows. Integrated on `main` via PR #6 at `0e6b8d1d5a5c6ef746a9ad2fa810b86f69cecfa4`. See [final acceptance and recorded evidence](S03.1-USERS.md#final-owner-acceptance-and-integration) and [INDEX](INDEX.md).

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
- S01.3 left hashing capacity and abuse verification to S02.1; the measured S02.1 reference profile does not establish a general production capacity guarantee. The historical subset is superseded. Administrator self-grant remains open at S07.11 before collection grant implementation; identity must encode neither outcome. Preserve all [consumer obligations](PLATFORM-ACCEPTANCE.md#s013-and-s045a--early-r14-authorization-and-egress-research), including later R14/A13 restore reconciliation.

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
