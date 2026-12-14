"""Explicit PostgreSQL upgrade for the verified managed target."""

import asyncio
import sys

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import Connection

from .postgres import PostgresSettings, dispose, load_managed_postgres, transaction
from .schema import SCHEMA_LOCK, database_revisions, migration_config, schema_head


class MigrationBusy(RuntimeError):
    pass


class IncompatibleSchema(RuntimeError):
    pass


async def upgrade(settings: PostgresSettings, config: Config) -> None:
    script = ScriptDirectory.from_config(config)
    head = schema_head(config)
    ancestors = {revision.revision for revision in script.iterate_revisions(head, "base")}

    def run_upgrade(connection: Connection) -> None:
        current = database_revisions(connection)
        if len(current) > 1 or any(revision not in ancestors for revision in current):
            raise IncompatibleSchema
        config.attributes["connection"] = connection
        try:
            command.upgrade(config, head)
        finally:
            config.attributes.pop("connection", None)
        if database_revisions(connection) != (head,):
            raise IncompatibleSchema

    engine = settings.engine(migration=True)
    try:
        async with transaction(engine) as connection:
            await connection.execute(text("SET LOCAL lock_timeout = '2s'"))
            await connection.execute(text("SET LOCAL statement_timeout = '60s'"))
            locked = await connection.scalar(
                text("SELECT pg_catalog.pg_try_advisory_xact_lock(:key)"), {"key": SCHEMA_LOCK},
            )
            if not locked:
                raise MigrationBusy
            await connection.run_sync(run_upgrade)
    finally:
        await dispose(engine)


def main() -> int:
    try:
        asyncio.run(upgrade(load_managed_postgres(), migration_config()))
    except MigrationBusy:
        print("PostgreSQL schema lock is busy. Retry after the current operation finishes.", file=sys.stderr)
    except IncompatibleSchema:
        print("PostgreSQL revision is incompatible with this migration tree.", file=sys.stderr)
    except Exception as exc:
        # Driver and migration exception text can include SQL or connection details.
        print(f"PostgreSQL upgrade failed ({type(exc).__name__}).", file=sys.stderr)
    else:
        print("PostgreSQL schema is at the packaged revision.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
