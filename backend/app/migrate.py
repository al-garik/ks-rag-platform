"""Explicit PostgreSQL upgrade for the verified managed target."""

import argparse
import asyncio
import os
import re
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


class PreviewMaintenanceRequired(IncompatibleSchema):
    pass


class UnversionedDatabase(IncompatibleSchema):
    pass


# PostgreSQL records dependencies on public for schema objects, including
# routines and types that would be missed by checking relations alone.
HAS_UNVERSIONED_OBJECTS = text("""
    SELECT EXISTS (
        SELECT FROM pg_catalog.pg_namespace
        WHERE nspname NOT IN ('pg_catalog', 'pg_toast', 'information_schema', 'public')
          AND nspname !~ '^pg_(toast_)?temp_[0-9]+$'
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_depend AS dependency
        JOIN pg_catalog.pg_namespace AS namespace ON namespace.oid = dependency.refobjid
        WHERE dependency.refclassid = 'pg_catalog.pg_namespace'::pg_catalog.regclass
          AND namespace.nspname = 'public'
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_extension WHERE extname <> 'plpgsql'
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_largeobject_metadata
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_publication
    )
""")


async def upgrade(settings: PostgresSettings, config: Config, *, managed_preview=False) -> None:
    # CLI flags may request stricter checks but cannot turn a managed target
    # into an isolated fixture. The loader verifies isolated profile provenance.
    managed_preview = managed_preview or not settings.isolated_test
    script = ScriptDirectory.from_config(config)
    head = schema_head(config)
    ancestors = {revision.revision for revision in script.iterate_revisions(head, "base")}

    def run_upgrade(connection: Connection) -> None:
        current = database_revisions(connection)
        if len(current) > 1 or any(revision not in ancestors for revision in current):
            raise IncompatibleSchema
        if not current and connection.scalar(HAS_UNVERSIONED_OBJECTS):
            raise UnversionedDatabase("unversioned PostgreSQL database contains existing objects")
        from .model_registry.runtime_migration import R1_SCHEMA

        fingerprint = config.attributes.get('r1_preview_fingerprint')
        if managed_preview and head == R1_SCHEMA and current and current != (head,) and fingerprint is None:
            raise PreviewMaintenanceRequired
        if fingerprint is not None and current != ('s045d_resource_capacity',):
            raise PreviewMaintenanceRequired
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--managed-preview', action='store_true')
    parser.add_argument('--r1-preview-cutover', action='store_true')
    args = parser.parse_args(argv)
    try:
        config = migration_config()
        if args.r1_preview_cutover:
            if not args.managed_preview:
                raise PreviewMaintenanceRequired
            from .model_registry.runtime_migration import R1_SCHEMA

            fingerprint = os.environ.get('RAG_R1_PREVIEW_FINGERPRINT', '')
            if schema_head(config) != R1_SCHEMA or re.fullmatch(r'[0-9a-f]{64}', fingerprint) is None:
                raise IncompatibleSchema
            config.attributes['r1_preview_fingerprint'] = fingerprint
        asyncio.run(upgrade(load_managed_postgres(), config, managed_preview=args.managed_preview))
    except MigrationBusy:
        print("PostgreSQL schema lock is busy. Retry after the current operation finishes.", file=sys.stderr)
    except UnversionedDatabase:
        print("PostgreSQL initialization refused. The unversioned database contains existing objects.", file=sys.stderr)
    except PreviewMaintenanceRequired:
        print("Existing preview upgrade requires verified backend maintenance and frozen inventory.", file=sys.stderr)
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
