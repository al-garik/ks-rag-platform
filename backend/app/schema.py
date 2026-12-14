"""The schema version and lock shared by readiness and migrations."""

from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncConnection


ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
VERSION_SCHEMA = "public"
SCHEMA_LOCK = 0x4B535241470012  # Reserved by this application, per PostgreSQL database.


def migration_config() -> Config:
    return Config(str(ALEMBIC_INI))


def schema_head(config: Config) -> str:
    head = ScriptDirectory.from_config(config).get_current_head()
    if head is None:
        raise RuntimeError("no packaged PostgreSQL revision")
    return head


def database_revisions(connection: Connection) -> tuple[str, ...]:
    context = MigrationContext.configure(connection, opts={"version_table_schema": VERSION_SCHEMA})
    return context.get_current_heads()


async def schema_ready(connection: AsyncConnection, head: str) -> bool:
    await connection.execute(text("SET TRANSACTION READ ONLY"))
    writable = await connection.scalar(text(
        "SELECT NOT pg_catalog.pg_is_in_recovery() "
        "AND pg_catalog.current_setting('default_transaction_read_only') = 'off'"
    ))
    if not writable:
        return False
    locked = await connection.scalar(
        text("SELECT pg_catalog.pg_try_advisory_xact_lock_shared(:key)"), {"key": SCHEMA_LOCK},
    )
    return bool(locked) and await connection.run_sync(database_revisions) == (head,)
