# S01.2 — PostgreSQL control-plane substrate

State: activated after the owner accepted S01.1 and ADR-0050 on 2026-12-14. S01.1 implementation and decision integrated at `d0c4d6a3156fe4362133e058c5fb606415bc1884`. Begin from current `main`; verify the final SHA, working tree and managed environment at entry. S01.1 evidence and the accepted tooling decision are recorded in [ADR-0050](../../decisions/ADR-0050-postgresql-access-and-migrations.md), [proof](../../research/S01.1-POSTGRESQL-TOOLING.md) and [execution ledger](INDEX.md).

## Outcome and scope

Implement the accepted SQLAlchemy Core async 2.1.10, asyncpg 0.32.0 and Alembic 1.20.1 path. Deliver bounded async engine/connection-pool lifecycle, trusted configuration loading, explicit readiness including PostgreSQL failure, application transaction/access conventions, the Alembic environment and reviewed migration ownership. Use synthetic fixtures with the existing isolated PostgreSQL test service. Do not introduce identity, registry, job or knowledge schemas.

## Required acceptance

- Verify clean and supported upgrade migrations, restart, transaction rollback, PostgreSQL-unavailable readiness behavior, bounded pool acquisition/disposal, protected configuration and dev/test data isolation.
- Exercise concurrent migration attempts and lock contention; document and verify the selected serialization/failure behavior.
- Before using non-transactional migration operations, provide a reviewed recovery or compensation plan and fault-injection evidence. S01.1 proved rollback only for the tested PostgreSQL transactional DDL/data case.
- Obtain independent Quality Engineer review and any further review required by the actual findings. Record exact commands, outcomes, limitations, acceptance and integrated SHA before the next task.

## Carried-forward technical risk

An earlier targeted `test_owned_process_group_shutdown_stops_all_descendants` run raised `LifecycleError: refusing to signal process group ... checkout ownership changed` after SIGTERM. A later full integration run passed, including that test, but no root-cause analysis or targeted fix established why the earlier failure occurred. Treat this as unresolved and non-reproduced, not fixed. Reassess it if S01.2 changes process lifecycle or if the failure recurs.

## Resources and stop condition

Reuse the managed preview at 5173/8080 and the existing `ks-rag-dev` services. Use only the serial `ks-rag-test` slot for integration, preserve its named volumes, and never start a parallel test environment. No private corpus or model endpoint is required for this substrate task. Stop after S01.2 acceptance; do not activate a later task here.

[S01.2 technical acceptance](PLATFORM-ACCEPTANCE.md#s012--postgresql-control-plane-substrate), [delivery workflow](../14-DELIVERY-WORKFLOW.md), [model routing](../15-MODEL-ROUTING.md).

Implementation, verification evidence and the proposed next-task brief are tracked in the [S01.2 substrate record](S01.2-POSTGRESQL-SUBSTRATE.md).
