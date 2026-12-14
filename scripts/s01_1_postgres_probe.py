#!/usr/bin/env python3
"""Probe SQLAlchemy Core, asyncpg, and Alembic on the isolated PostgreSQL slot."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import alembic
import asyncpg
import sqlalchemy
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine


ROOT = Path(__file__).resolve().parents[1]
TEST_PROJECT = "ks-rag-test"
COMPOSE_ARGS = [
    "docker",
    "compose",
    "--env-file",
    str(ROOT / ".runtime" / "ks-rag-test-db.env"),
    "-p",
    TEST_PROJECT,
    "-f",
    str(ROOT / "compose.yaml"),
    "-f",
    str(ROOT / "compose.test.yaml"),
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def command(
    args: list[str],
    *,
    env: dict[str, str] | None = None,
    input_text: str | None = None,
    redact: tuple[str, ...] = (),
) -> str:
    result = subprocess.run(
        args, cwd=ROOT, env=env, input=input_text, text=True, capture_output=True
    )
    output = (result.stdout or "") + (result.stderr or "")
    for secret in redact:
        output = output.replace(secret, "[redacted]")
    if result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {args[0]}\n{output.strip()}")
    return output.strip()


def postgres_address() -> str:
    container_id = command([*COMPOSE_ARGS, "ps", "-q", "postgres"]).strip()
    if not container_id:
        raise RuntimeError("the managed isolated PostgreSQL service is not running")
    details = command([
        "docker", "inspect", "--format",
        '{"labels":{{json .Config.Labels}},"networks":{{json .NetworkSettings.Networks}}}', container_id,
    ])
    container = json.loads(details)
    labels = container["labels"]
    if labels.get("com.docker.compose.project") != TEST_PROJECT or labels.get(
        "com.docker.compose.service"
    ) != "postgres":
        raise RuntimeError("refusing to connect to a PostgreSQL container outside the test project")
    networks = container["networks"]
    address = next(
        (network.get("IPAddress") for name, network in networks.items() if name.startswith(TEST_PROJECT)),
        None,
    )
    if not address:
        raise RuntimeError("the isolated PostgreSQL service has no test-network address")
    return str(ipaddress.ip_address(address))


def create_probe_role(role: str, password: str) -> None:
    quoted_role = f'"{role}"'
    quoted_password = "'" + password.replace("'", "''") + "'"
    sql = (
        "BEGIN;\n"
        f"CREATE ROLE {quoted_role} LOGIN PASSWORD {quoted_password};\n"
        f"SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), {role!r}) \\gexec\n"
        f"GRANT USAGE, CREATE ON SCHEMA public TO {quoted_role};\n"
        "COMMIT;\n"
    )
    local_psql(input_text=sql, redact=(password,))


def local_psql(*args: str, input_text: str | None = None, redact: tuple[str, ...] = ()) -> str:
    return command(
        [
            *COMPOSE_ARGS,
            "exec",
            "-T",
            "postgres",
            "sh",
            "-c",
            'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 "$@"',
            "s01-psql",
            *args,
        ],
        input_text=input_text,
        redact=redact,
    )


def drop_probe_role(role: str) -> None:
    if not role.startswith("s011_") or len(role) != 17 or any(
        character not in "0123456789abcdef" for character in role[5:]
    ):
        raise RuntimeError("refusing to drop a role outside the S01.1 probe namespace")
    quoted_role = f'"{role}"'
    sql = f"DROP OWNED BY {quoted_role};\nDROP ROLE {quoted_role};\n"
    local_psql(input_text=sql)


def remove_orphan_probe_roles() -> None:
    # Remove only the unique role names reserved by an interrupted S01.1 run.
    output = local_psql("-Atc", "SELECT rolname FROM pg_roles WHERE rolname ~ '^s011_[0-9a-f]{12}$'")
    for role in output.splitlines():
        if role:
            drop_probe_role(role)


def write_fixture(directory: Path, token: str, table: str, failed_table: str, version_table: str) -> Path:
    versions = directory / "versions"
    versions.mkdir()
    (directory / "env.py").write_text(
        """import asyncio
import os
from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

version_table = os.environ['S01_1_VERSION_TABLE']

def run_migrations(connection):
    context.configure(connection=connection, version_table=version_table)
    with context.begin_transaction():
        context.run_migrations()

async def run_online():
    engine = create_async_engine(os.environ['S01_1_DATABASE_URL'])
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()

def run_offline():
    context.configure(
        url=os.environ['S01_1_DATABASE_URL_REVIEW'],
        literal_binds=True,
        dialect_opts={'paramstyle': 'named'},
        version_table=version_table,
    )
    with context.begin_transaction():
        context.run_migrations()

if context.is_offline_mode():
    run_offline()
else:
    asyncio.run(run_online())
""",
        encoding="utf-8",
    )
    base = f"base_{token}"
    upgrade = f"upgrade_{token}"
    failure = f"failure_{token}"
    (versions / f"{base}.py").write_text(
        f"""from alembic import op
import sqlalchemy as sa

revision = {base!r}
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table({table!r}, sa.Column('id', sa.Integer(), primary_key=True), sa.Column('label', sa.Text(), nullable=False))
    op.execute(sa.text("INSERT INTO {table} (id, label) VALUES (1, 'seeded')"))

def downgrade():
    op.drop_table({table!r})
""",
        encoding="utf-8",
    )
    (versions / f"{upgrade}.py").write_text(
        f"""from alembic import op
import sqlalchemy as sa

revision = {upgrade!r}
down_revision = {base!r}
branch_labels = None
depends_on = None

def upgrade():
    op.add_column({table!r}, sa.Column('stage', sa.Text(), nullable=False, server_default='upgraded'))

def downgrade():
    op.drop_column({table!r}, 'stage')
""",
        encoding="utf-8",
    )
    failed_path = versions / f"{failure}.py"
    failed_path.write_text(
        f"""from alembic import op
import sqlalchemy as sa

revision = {failure!r}
down_revision = {upgrade!r}
branch_labels = None
depends_on = None

def upgrade():
    op.create_table({failed_table!r}, sa.Column('id', sa.Integer(), primary_key=True), sa.Column('label', sa.Text(), nullable=False))
    op.execute(sa.text("INSERT INTO {failed_table} (id, label) VALUES (1, 'partial')"))
    raise RuntimeError('intentional S01.1 migration fault')

def downgrade():
    op.drop_table({failed_table!r})
""",
        encoding="utf-8",
    )
    (directory / "alembic.ini").write_text(
        f"[alembic]\nscript_location = {directory}\n",
        encoding="utf-8",
    )
    return failed_path


def run_alembic(executable: str, config: Path, *args: str, env: dict[str, str], expected_failure: bool = False) -> str:
    result = subprocess.run(
        [executable, "-c", str(config), *args], cwd=ROOT, env=env, text=True, capture_output=True
    )
    output = (result.stdout or "") + (result.stderr or "")
    output = output.replace(env["S01_1_DATABASE_URL"], "[database URL redacted]")
    failed = result.returncode != 0
    if failed != expected_failure:
        state = "failed unexpectedly" if failed else "succeeded unexpectedly"
        raise RuntimeError(f"Alembic {' '.join(args)} {state}:\n{output.strip()}")
    return output


async def prove() -> None:
    try:
        await _prove()
        return
    except Exception as error:
        error_type = type(error).__name__
    # Keep the legacy probe's credential-bearing frames out of test diagnostics.
    raise RuntimeError(f"S01.1 PostgreSQL probe failed ({error_type}).")


async def _prove() -> None:
    address = postgres_address()
    script = shutil.which("alembic")
    if script is None:
        raise RuntimeError("the locked Alembic command is unavailable")
    remove_orphan_probe_roles()
    database = local_psql("-Atc", "SELECT current_database()").strip()
    if not database or not database.replace("_", "").isalnum():
        raise RuntimeError("the isolated PostgreSQL service returned an invalid database name")
    token = uuid.uuid4().hex[:12]
    user = f"s011_{token}"
    password = secrets.token_urlsafe(32)
    create_probe_role(user, password)

    try:
        await run_probe(address, script, database, user, password, token)
    finally:
        drop_probe_role(user)


async def run_probe(address: str, script: str, database: str, user: str, password: str, token: str) -> None:
    url = URL.create(
        "postgresql+asyncpg", username=user, password=password, host=address, port=5432, database=database
    )
    database_url = url.render_as_string(hide_password=False)
    review_url = url.render_as_string(hide_password=True)
    table = f"s011_{token}_items"
    failed_table = f"s011_{token}_partial"
    version_table = f"s011_alembic_{token}"
    upgrade_revision = f"upgrade_{token}"
    failure_revision = f"failure_{token}"
    env = os.environ.copy()
    env["S01_1_DATABASE_URL"] = database_url
    env["S01_1_DATABASE_URL_REVIEW"] = review_url
    env["S01_1_VERSION_TABLE"] = version_table
    print(
        f"Tool versions: SQLAlchemy {sqlalchemy.__version__}; "
        f"Alembic {alembic.__version__}; asyncpg {asyncpg.__version__}"
    )

    engine = None
    try:
        engine = create_async_engine(database_url, pool_size=1, max_overflow=0)
        async with engine.connect() as connection:
            server_version = (await connection.execute(text("SHOW server_version"))).scalar_one()
            require(server_version == "18.7", f"expected pinned PostgreSQL 18.7, got {server_version}")
            dialect = connection.dialect
            require(
                dialect.name == "postgresql" and dialect.driver == "asyncpg",
                f"expected PostgreSQL/asyncpg dialect, got {dialect.name}/{dialect.driver}",
            )
            value = (await connection.execute(text("SELECT CAST(:value AS integer)"), {"value": 23})).scalar_one()
            require(value == 23, f"bound SQL returned {value!r}, expected 23")
        print(f"Connected through SQLAlchemy Core async / asyncpg to PostgreSQL {server_version}.")

        with tempfile.TemporaryDirectory(prefix="ks-rag-s011-") as temporary:
            directory = Path(temporary)
            failed_path = write_fixture(directory, token, table, failed_table, version_table)
            config = directory / "alembic.ini"
            review = run_alembic(
                script,
                config,
                "upgrade",
                "--sql",
                f"base:{upgrade_revision}",
                env=env,
            )
            require(
                f"CREATE TABLE {table}" in review and "ADD COLUMN stage" in review,
                "offline migration SQL is missing the expected table or additive upgrade",
            )
            print("Alembic offline SQL review contains the expected table and additive upgrade.")

            run_alembic(script, config, "upgrade", upgrade_revision, env=env)
            async with engine.connect() as connection:
                row = (await connection.execute(text(f"SELECT id, label, stage FROM {table}"))).one()
                require(tuple(row) == (1, "seeded", "upgraded"), f"unexpected upgraded row: {tuple(row)!r}")
                revision = await connection.scalar(text(f"SELECT version_num FROM {version_table}"))
                require(revision == upgrade_revision, f"expected revision {upgrade_revision}, got {revision}")
            print("Clean upgrade created the expected synthetic row and revision; existing data is preserved.")

            try:
                async with engine.begin() as connection:
                    await connection.execute(text(f"INSERT INTO {table} (id, label) VALUES (99, 'must-rollback')"))
                    raise RuntimeError("intentional explicit transaction rollback")
            except RuntimeError as exc:
                require(
                    str(exc) == "intentional explicit transaction rollback",
                    f"unexpected explicit-transaction error: {exc}",
                )
            else:
                raise RuntimeError("explicit transaction fault injection did not raise")
            async with engine.connect() as connection:
                count = await connection.scalar(text(f"SELECT count(*) FROM {table} WHERE id = 99"))
                require(count == 0, f"explicit transaction left {count} partial rows")
            print("Explicit SQL transaction rolled back the inserted row after an injected exception.")

            failure_output = run_alembic(
                script, config, "upgrade", "head", env=env, expected_failure=True
            )
            require(
                "intentional S01.1 migration fault" in failure_output,
                "failed migration did not report the injected fault",
            )
            async with engine.connect() as connection:
                absent = await connection.scalar(text("SELECT to_regclass(:name)"), {"name": f"public.{failed_table}"})
                revision = await connection.scalar(text(f"SELECT version_num FROM {version_table}"))
                rows = await connection.scalar(text(f"SELECT count(*) FROM {table}"))
                require(absent is None, "failed migration left its DDL table behind")
                require(revision == upgrade_revision, f"failed migration moved revision to {revision}")
                require(rows == 1, f"failed migration altered prior data; row count {rows}")
            print("Injected migration failure rolled back its DDL/data and kept the prior revision/data.")

            failed_path.write_text(
                f"""from alembic import op
import sqlalchemy as sa

revision = {failure_revision!r}
down_revision = {upgrade_revision!r}
branch_labels = None
depends_on = None

def upgrade():
    op.create_table({failed_table!r}, sa.Column('id', sa.Integer(), primary_key=True), sa.Column('label', sa.Text(), nullable=False))
    op.execute(sa.text("INSERT INTO {failed_table} (id, label) VALUES (1, 'recovered')"))

def downgrade():
    op.drop_table({failed_table!r})
""",
                encoding="utf-8",
            )
            run_alembic(script, config, "upgrade", "head", env=env)
            run_alembic(script, config, "upgrade", "head", env=env)
            async with engine.connect() as connection:
                recovered = await connection.scalar(text(f"SELECT label FROM {failed_table} WHERE id = 1"))
                revision = await connection.scalar(text(f"SELECT version_num FROM {version_table}"))
                row = (await connection.execute(text(f"SELECT id, label, stage FROM {table}"))).one()
                require(recovered == "recovered", f"unexpected recovered row: {recovered!r}")
                require(revision == failure_revision, f"expected revision {failure_revision}, got {revision}")
                require(tuple(row) == (1, "seeded", "upgraded"), f"unexpected final row: {tuple(row)!r}")
            print("Corrected migration recovered on rerun; repeated upgrade is idempotent and prior data remains.")
    finally:
        if engine is not None:
            try:
                async with engine.begin() as connection:
                    await connection.execute(text(f"DROP TABLE IF EXISTS {failed_table}"))
                    await connection.execute(text(f"DROP TABLE IF EXISTS {table}"))
                    await connection.execute(text(f"DROP TABLE IF EXISTS {version_table}"))
            finally:
                await engine.dispose()


if __name__ == "__main__":
    asyncio.run(prove())
