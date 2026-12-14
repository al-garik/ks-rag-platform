import asyncio
import os
import subprocess
import sys
import time
from dataclasses import replace

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, TimeoutError as PoolTimeout

from backend.app import migrate
from backend.app.main import create_app
from backend.app.postgres import load_managed_postgres, transaction
from backend.app.schema import migration_config
from scripts import dev


pytestmark = pytest.mark.skipif(
    os.environ.get("KS_RAG_RUN_S012") != "1", reason="requires the managed serial PostgreSQL test slot"
)


def docker(*args, input_text=None):
    result = dev.run(["docker", *args], check=False, capture=True, input=input_text, timeout=30)
    if result.returncode:
        pytest.fail(f"isolated test Docker operation {args[0]} failed with status {result.returncode}")
    return result.stdout.strip()


@pytest.fixture
def isolated_database(monkeypatch):
    with dev.isolated_postgres() as (target, profile):
        for key, value in dev.postgres_environment(True, target, profile).items():
            if key.startswith("RAG_"):
                monkeypatch.setenv(key, value)
        yield load_managed_postgres(), target[0]


@pytest.fixture
def revisions(tmp_path):
    config = migration_config()
    source = dev.ROOT / "backend" / "migrations"
    versions = tmp_path / "versions"
    versions.mkdir()
    (tmp_path / "env.py").write_bytes((source / "env.py").read_bytes())
    base = "versions/001_control_plane_baseline.py"
    (tmp_path / base).write_bytes((source / base).read_bytes())
    config.set_main_option("script_location", str(tmp_path))

    def add_revision(revision, parent, body):
        (versions / f"{revision}.py").write_text(
            "from alembic import op\n"
            "import sqlalchemy as sa\n"
            f"revision = {revision!r}\n"
            f"down_revision = {parent!r}\n"
            "def upgrade():\n"
            + "".join(f"    {line}\n" for line in body.splitlines()),
            encoding="utf-8",
        )

    return config, add_revision


async def readiness(client, expected):
    response = await client.get("/api/readyz")
    assert response.status_code == expected
    assert response.json() == {"status": "ready" if expected == 200 else "unavailable"}
    assert response.headers["cache-control"] == "no-store"
    assert (await client.get("/api/healthz")).json() == {"status": "ok"}


def test_baseline_startup_readiness_restart_and_lifespan_cleanup(isolated_database, revisions):
    settings, container = isolated_database
    config, _ = revisions

    async def scenario():
        app = create_app(settings_loader=lambda: settings, config_loader=lambda: config)
        dormant_app = create_app(settings_loader=lambda: settings, config_loader=lambda: config)
        inspector = settings.engine(migration=True)
        try:
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test",
            ) as client:
                engine = app.state.postgres[0]
                await readiness(client, 503)
                async with inspector.connect() as connection:
                    assert await connection.scalar(text("SHOW server_version")) == "18.7"
                    assert await connection.scalar(text("SELECT to_regclass('public.alembic_version')")) is None
                await migrate.upgrade(settings, config)
                await readiness(client, 200)
                await migrate.upgrade(settings, config)
                async with inspector.connect() as connection:
                    tables = await connection.scalars(text(
                        "SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'"
                    ))
                    assert tables.all() == ["alembic_version"]
                async with inspector.begin() as connection:
                    await connection.execute(text("LOCK TABLE public.alembic_version IN ACCESS EXCLUSIVE MODE"))
                    start = time.monotonic()
                    await readiness(client, 503)
                    assert 2.8 <= time.monotonic() - start < 4
                await readiness(client, 200)

                try:
                    docker("stop", "--time", "5", container)
                    await readiness(client, 503)
                    async with dormant_app.router.lifespan_context(dormant_app), httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=dormant_app), base_url="http://test",
                    ) as cold_client:
                        await readiness(cold_client, 503)
                        docker("start", container)
                        deadline = time.monotonic() + 10
                        while (await cold_client.get("/api/readyz")).status_code != 200:
                            assert time.monotonic() < deadline
                            await asyncio.sleep(0.1)
                        await readiness(client, 200)
                        assert app.state.postgres[0] is engine
                finally:
                    if docker("inspect", "--format", "{{.State.Running}}", container) != "true":
                        docker("start", container)
            assert app.state.postgres is None and dormant_app.state.postgres is None
            async with inspector.connect() as connection:
                assert await connection.scalar(text(
                    "SELECT count(*) FROM pg_catalog.pg_stat_activity "
                    "WHERE datname = current_database() AND pid <> pg_backend_pid()"
                )) == 0
        finally:
            await inspector.dispose()

    asyncio.run(scenario())


@pytest.mark.parametrize("existing", [
    "fresh", "table", "empty_history", "history_only", "function", "extra_schema", "large_object", "publication",
])
def test_initialization_requires_a_fresh_database(isolated_database, existing, revisions):
    settings, _ = isolated_database
    config, _ = revisions

    async def scenario():
        engine = settings.engine(migration=True)
        large_object = None
        try:
            async with engine.begin() as connection:
                if existing in {"table", "empty_history"}:
                    await connection.execute(text("CREATE TABLE public.legacy_fixture (value integer)"))
                    await connection.execute(text("INSERT INTO public.legacy_fixture VALUES (17)"))
                if existing in {"empty_history", "history_only"}:
                    await connection.execute(text(
                        "CREATE TABLE public.alembic_version (version_num varchar(32) PRIMARY KEY)"
                    ))
                if existing == "function":
                    await connection.execute(text(
                        "CREATE FUNCTION public.legacy_fixture() RETURNS integer LANGUAGE sql AS 'SELECT 17'"
                    ))
                if existing == "extra_schema":
                    await connection.execute(text("CREATE SCHEMA other_fixture"))
                    await connection.execute(text("CREATE SEQUENCE other_fixture.legacy_fixture"))
                if existing == "large_object":
                    large_object = await connection.scalar(text(
                        "SELECT pg_catalog.lo_from_bytea(0, convert_to('legacy fixture', 'UTF8'))"
                    ))
                if existing == "publication":
                    await connection.execute(text("CREATE PUBLICATION legacy_fixture"))

            if existing == "fresh":
                await migrate.upgrade(settings, config)
                await migrate.upgrade(settings, config)
                async with engine.connect() as connection:
                    revisions = await connection.scalars(text("SELECT version_num FROM public.alembic_version"))
                    assert revisions.all() == ["s012_base"]
                return

            with pytest.raises(migrate.IncompatibleSchema, match="unversioned"):
                await migrate.upgrade(settings, config)
            async with engine.connect() as connection:
                has_history = await connection.scalar(text("SELECT to_regclass('public.alembic_version') IS NOT NULL"))
                assert has_history == (existing in {"empty_history", "history_only"})
                if has_history:
                    assert await connection.scalar(text("SELECT count(*) FROM public.alembic_version")) == 0
                if existing in {"table", "empty_history"}:
                    assert await connection.scalar(text("SELECT value FROM public.legacy_fixture")) == 17
                if existing == "function":
                    assert await connection.scalar(text("SELECT public.legacy_fixture()")) == 17
                if existing == "extra_schema":
                    assert await connection.scalar(text("SELECT to_regclass('other_fixture.legacy_fixture') IS NOT NULL"))
                if existing == "large_object":
                    assert await connection.scalar(
                        text("SELECT pg_catalog.lo_get(CAST(:object AS oid))"), {"object": large_object},
                    ) == b"legacy fixture"
                if existing == "publication":
                    assert await connection.scalar(text(
                        "SELECT EXISTS (SELECT FROM pg_catalog.pg_publication WHERE pubname = 'legacy_fixture')"
                    ))
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_failed_authentication_traceback_redacts_disposable_password(isolated_database, tmp_path):
    settings, _ = isolated_database
    sentinel = "synthetic_wrong_password_for_postgres_traceback"
    case = tmp_path / "test_failed_connection.py"
    case.write_text(
        "import asyncio\n"
        "import os\n"
        "import pytest\n"
        "from dataclasses import replace\n"
        "from backend.app.postgres import load_managed_postgres, transaction\n"
        "\n"
        "@pytest.mark.parametrize('migration', [False, True])\n"
        "def test_failed_connection(migration):\n"
        "    async def query():\n"
        "        settings = replace(load_managed_postgres(), password=os.environ['TRACEBACK_SENTINEL'])\n"
        "        engine = settings.engine(migration=migration)\n"
        "        try:\n"
        "            async with transaction(engine):\n"
        "                pass\n"
        "        finally:\n"
        "            await engine.dispose()\n"
        "    asyncio.run(query())\n",
        encoding="utf-8",
    )
    env = {**os.environ, "TRACEBACK_SENTINEL": sentinel, "PYTEST_ADDOPTS": ""}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--tb=long", "--showlocals", str(case)],
        cwd=dev.ROOT, env=env, text=True, capture_output=True, timeout=15,
    )
    diagnostic = result.stdout + result.stderr
    if sentinel in diagnostic:
        pytest.fail("the failed pytest run exposed the synthetic connection credential", pytrace=False)
    if result.returncode != 1 or diagnostic.count("PostgresConnectionError: PostgreSQL authentication failed") != 2:
        pytest.fail("expected safe PostgreSQL authentication errors for both engines", pytrace=False)

    async def scenario():
        await migrate.upgrade(settings, migration_config())
        for connection_settings, expected in ((settings, 200), (replace(settings, password=sentinel), 503)):
            app = create_app(settings_loader=lambda: connection_settings)
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test",
            ) as client:
                await readiness(client, expected)

    asyncio.run(scenario())


def test_pool_bounds_and_transactions_recover_after_failure_and_cancellation(isolated_database):
    settings, _ = isolated_database

    async def scenario():
        engine = settings.engine(pool_size=1)
        inspector = settings.engine(migration=True)
        insert = text("INSERT INTO public.substrate_fixture VALUES (:id, :label)")
        try:
            async with transaction(engine) as connection:
                await connection.execute(text(
                    "CREATE TABLE public.substrate_fixture (id integer PRIMARY KEY, label text NOT NULL)"
                ))
                literal = "a'); DROP TABLE substrate_fixture; --"
                await connection.execute(insert, {"id": 1, "label": literal})

            with pytest.raises(ValueError, match="abort transaction"):
                async with transaction(engine) as connection:
                    await connection.execute(insert, {"id": 2, "label": "rollback"})
                    raise ValueError("abort transaction")
            with pytest.raises(DBAPIError):
                async with transaction(engine) as connection:
                    await connection.execute(insert, {"id": 3, "label": "rollback"})
                    await connection.execute(insert, {"id": 1, "label": "duplicate"})

            waiting = asyncio.Event()

            async def waiting_checkout():
                waiting.set()
                async with transaction(engine):
                    pytest.fail("another connection exceeded the pool capacity")

            async with transaction(engine):
                start = time.monotonic()
                with pytest.raises((PoolTimeout, TimeoutError)):
                    async with transaction(engine):
                        pytest.fail("pool did not enforce capacity")
                assert 1.8 <= time.monotonic() - start < 3.5
                waiter = asyncio.create_task(waiting_checkout())
                await waiting.wait()
                waiter.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await waiter

            active = asyncio.Event()

            async def cancelled_transaction():
                async with transaction(engine) as connection:
                    await connection.execute(insert, {"id": 4, "label": "cancelled"})
                    active.set()
                    await connection.execute(text("SELECT pg_catalog.pg_sleep(30)"))

            borrower = asyncio.create_task(cancelled_transaction())
            await asyncio.wait_for(active.wait(), 3)
            borrower.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(borrower, 3)
            async with transaction(engine) as connection:
                assert await connection.scalar(text("SELECT 1")) == 1
            async with inspector.connect() as connection:
                rows = await connection.execute(text("SELECT id, label FROM public.substrate_fixture ORDER BY id"))
                assert rows.all() == [(1, literal)]
        finally:
            await engine.dispose()
            await inspector.dispose()

    asyncio.run(scenario())


def test_supported_upgrade_failure_and_incompatible_revisions(isolated_database, revisions):
    settings, _ = isolated_database
    config, add = revisions
    add("fixture_one", "s012_base", """
op.create_table("fixture", sa.Column("id", sa.Integer, primary_key=True), schema="public")
op.execute("INSERT INTO public.fixture VALUES (1)")
""".strip())

    async def scenario():
        inspector = settings.engine(migration=True)
        try:
            await migrate.upgrade(settings, config)
            add("fixture_two", "fixture_one", """
op.create_table("partial_fixture", sa.Column("id", sa.Integer, primary_key=True), schema="public")
op.execute("INSERT INTO public.fixture VALUES (2)")
op.execute("SELECT 1 / 0")
""".strip())
            app = create_app(settings_loader=lambda: settings, config_loader=lambda: config)
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test",
            ) as client:
                await readiness(client, 503)
                with pytest.raises(DBAPIError):
                    await migrate.upgrade(settings, config)
                async with inspector.connect() as connection:
                    assert await connection.scalar(text("SELECT to_regclass('public.partial_fixture')")) is None
                    assert await connection.scalar(text("SELECT version_num FROM public.alembic_version")) == "fixture_one"
                    assert (await connection.scalars(text("SELECT id FROM public.fixture"))).all() == [1]
                add("fixture_two", "fixture_one", 'op.execute("INSERT INTO public.fixture VALUES (2)")')
                await migrate.upgrade(settings, config)
                await migrate.upgrade(settings, config)
                await readiness(client, 200)
                async with inspector.connect() as connection:
                    assert (await connection.scalars(text("SELECT id FROM public.fixture ORDER BY id"))).all() == [1, 2]
                for sql in (
                    "INSERT INTO public.alembic_version VALUES ('foreign_revision')",
                    "DELETE FROM public.alembic_version WHERE version_num = 'fixture_two'",
                ):
                    async with inspector.begin() as connection:
                        await connection.execute(text(sql))
                    await readiness(client, 503)
                    with pytest.raises(migrate.IncompatibleSchema):
                        await migrate.upgrade(settings, config)
                async with inspector.connect() as connection:
                    assert await connection.scalar(text("SELECT version_num FROM public.alembic_version")) == "foreign_revision"
        finally:
            await inspector.dispose()

    asyncio.run(scenario())


def test_concurrent_migration_and_ddl_lock_contention(isolated_database, revisions):
    settings, _ = isolated_database
    config, add = revisions
    add("fixture_one", "s012_base",
        'op.create_table("fixture", sa.Column("id", sa.Integer, primary_key=True), schema="public")')

    async def scenario():
        await migrate.upgrade(settings, config)
        app = create_app(settings_loader=lambda: settings, config_loader=lambda: config)
        inspector = settings.engine()
        try:
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test",
            ) as client:
                await readiness(client, 200)
                add("fixture_two", "fixture_one",
                    'op.add_column("fixture", sa.Column("extra", sa.Integer), schema="public")')
                async with inspector.begin() as connection:
                    await connection.execute(text("LOCK TABLE public.fixture IN ACCESS SHARE MODE"))
                    winner = asyncio.create_task(migrate.upgrade(settings, config))
                    try:
                        deadline = time.monotonic() + 1
                        while (await client.get("/api/readyz")).status_code != 503:
                            assert time.monotonic() < deadline
                            await asyncio.sleep(0.01)
                        start = time.monotonic()
                        with pytest.raises(migrate.MigrationBusy):
                            await migrate.upgrade(settings, config)
                        assert time.monotonic() - start < 1
                        with pytest.raises(DBAPIError) as error:
                            await asyncio.wait_for(winner, 3)
                        assert error.value.orig.sqlstate == "55P03"
                        assert await connection.scalar(text("SELECT version_num FROM public.alembic_version")) == "fixture_one"
                    finally:
                        if not winner.done():
                            winner.cancel()
                            await asyncio.gather(winner, return_exceptions=True)
                await readiness(client, 200)
                await migrate.upgrade(settings, config)
                await readiness(client, 503)  # This running app still expects the prior revision.
        finally:
            await inspector.dispose()

    asyncio.run(scenario())
