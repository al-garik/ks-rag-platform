# S01.2 — PostgreSQL control-plane substrate

The owner accepted S01.2 on 2026-12-14. The accepted implementation is integrated at `fd708ca878b99abcf87190b602d5455506e6a8d9`. No task is active. S01.3 awaits activation in a fresh session. See the [execution ledger](INDEX.md) and [accepted ADR-0050](../../decisions/ADR-0050-postgresql-access-and-migrations.md).

## Outcome and scope

Implement the accepted SQLAlchemy Core async 2.1.10, asyncpg 0.32.0 and Alembic 1.20.1 path. Deliver bounded async engine/connection-pool lifecycle, trusted configuration loading, explicit readiness including PostgreSQL failure, application transaction/access conventions, the Alembic environment and reviewed migration ownership. Use synthetic fixtures with the existing isolated PostgreSQL test service. Do not introduce identity, registry, job or knowledge schemas.

## Required acceptance

- Verify clean and supported upgrade migrations, restart, transaction rollback, PostgreSQL-unavailable readiness behavior, bounded pool acquisition/disposal, protected configuration and dev/test data isolation.
- Exercise concurrent migration attempts and lock contention; document and verify the selected serialization/failure behavior.
- Before using non-transactional migration operations, provide a reviewed recovery or compensation plan and fault-injection evidence. S01.1 proved rollback only for the tested PostgreSQL transactional DDL/data case.
- Obtain independent Quality Engineer review and any further review required by the actual findings. Record exact commands, outcomes, limitations, acceptance and integrated SHA before the next task.

## Carried-forward technical risk

The earlier process-group shutdown failure recurred during S01.2. The group scan was corrected to handle exiting processes, and the managed integration suite passed. Forced shutdown limits and future PostgreSQL obligations are recorded in the [S01.2 substrate record](S01.2-POSTGRESQL-SUBSTRATE.md).

## Resources and stop condition

S01.2 used the managed preview at 5173/8080, the existing `ks-rag-dev` services and the serial `ks-rag-test` slot. The next task brief is available for a fresh session in the [S01.2 substrate record](S01.2-POSTGRESQL-SUBSTRATE.md#s013-activation-brief).

[S01.2 technical acceptance](PLATFORM-ACCEPTANCE.md#s012--postgresql-control-plane-substrate), [delivery workflow](../14-DELIVERY-WORKFLOW.md), [model routing](../15-MODEL-ROUTING.md).

Implementation, verification evidence and the proposed next-task brief are tracked in the [S01.2 substrate record](S01.2-POSTGRESQL-SUBSTRATE.md).
