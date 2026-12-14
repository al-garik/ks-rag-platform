# ADR-0050: PostgreSQL access and migrations

Status: Accepted
Date / owner / related decision IDs: 2026-12-14 / accepted by owner on 2026-12-14 / D01, D22, D38, D50

## Context and required invariants

S01.1 must select established PostgreSQL access and migration tooling before persistent control-plane schemas. PostgreSQL 18.7 and CPython 3.12.16 are pinned. The managed environment already approves asyncpg 0.32.0. This decision excludes product tables, identity/registry schema, repositories and a custom migration framework.

## Alternatives and tradeoffs

- SQLAlchemy Core async with asyncpg and Alembic meets the explicit-SQL, async connection and revisioned migration requirements. The ORM is optional and is not selected for S01.2.
- Direct asyncpg plus handwritten SQL is already viable for critical queries, but would require a separate migration lifecycle if not paired with an established migration tool. It offers no material advantage for this task.
- Replacing asyncpg or building a custom migration framework has no demonstrated requirement and would add cost without resolving a measured failure.

## Reproducible evidence

The focused compatibility, license, live migration, rollback and recovery evidence is recorded in [S01.1 PostgreSQL tooling evidence](../research/S01.1-POSTGRESQL-TOOLING.md). The executable probe uses unique synthetic objects in the managed `ks-rag-test` PostgreSQL service and removes them after the run. No product schema or private corpus is used.

## Decision and rationale

Adopt SQLAlchemy Core async 2.1.10 with `asyncpg` 0.32.0 and Alembic 1.20.1, locked in `pyproject.toml` and `uv.lock`. Use SQLAlchemy `AsyncEngine`/`AsyncConnection` for lifecycle and explicit SQL/Core statements for application transactions. Use reviewed Alembic revision scripts for schema changes. Treat autogenerate as a draft aid only; review generated SQL before applying it. Do not select ORM conventions before a real consumer justifies them.

The pinned combination resolves and installs on CPython 3.12.16. It connects to the actual PostgreSQL 18.7 service. The proof confirms transactional row rollback, migration DDL/data rollback after an injected error, unchanged prior revision/data, successful recovery after correcting the revision, and idempotent repeated upgrade. SQLAlchemy and Alembic are MIT; asyncpg is Apache-2.0. The dependency licenses permit commercial use subject to retaining their notices and applicable Apache-2.0 obligations.

## Consequences, migration and rollback

S01.2 should implement bounded engine lifecycle, configuration loading, explicit readiness, transaction conventions and the initial Alembic environment using these pins. Migration revisions remain application-owned, reviewable source. No database is migrated implicitly by import or ORM metadata creation. PostgreSQL transactional DDL supports the proven rollback case; migrations that use non-transactional operations or external side effects need separate recovery design and verification. Reverting a released schema change requires a reviewed forward migration or a proven downgrade, not an assumption that all revisions are reversible.

## Acceptance IDs / unresolved issues

S01.1 evidence is complete and the owner accepted this decision on 2026-12-14. S01.2 is activated in [CURRENT](../docs/execution/CURRENT.md). No material compatibility or license blocker remains. The full integration suite passed on rerun; the earlier targeted process-group shutdown failure remains an unresolved technical risk because the rerun did not establish its root cause or a fix. See [S01.1 evidence](../research/S01.1-POSTGRESQL-TOOLING.md).
