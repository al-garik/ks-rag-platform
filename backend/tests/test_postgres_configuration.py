import asyncio
import os
import subprocess
import sys
import traceback

import asyncpg
import pytest

from backend.app import migrate
from backend.app.postgres import PostgresConfigurationError, PostgresConnectionError, PostgresSettings, load_managed_postgres


PROFILE = "ks-rag-test-app-" + "0" * 32 + ".env"
NAMESPACE = "s012_" + "0" * 32


@pytest.fixture
def managed_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("RAG_POSTGRES_HOST", "172.20.0.2")
    monkeypatch.setenv("RAG_DEV_MODE", "1")
    monkeypatch.setenv("RAG_TEST_MODE", "1")
    monkeypatch.setenv("RAG_TEST_POSTGRES_PROFILE", PROFILE)
    monkeypatch.setenv("DATABASE_URL", "ignored")
    path = tmp_path / PROFILE
    path.write_text(
        f"POSTGRES_USER={NAMESPACE}\nPOSTGRES_DB={NAMESPACE}\nPOSTGRES_PASSWORD=synthetic-secret_123\n",
        encoding="utf-8",
    )
    path.chmod(0o600)
    return path


def test_loads_only_selected_managed_namespace_and_redacts_repr(managed_environment, monkeypatch):
    settings = load_managed_postgres(managed_environment.parent)
    assert settings.host == "172.20.0.2"
    assert settings.database == settings.username == NAMESPACE
    assert "synthetic-secret" not in repr(settings)
    monkeypatch.setenv("RAG_TEST_MODE", "0")
    with pytest.raises(PostgresConfigurationError, match="invalid"):
        load_managed_postgres(managed_environment.parent)


def test_existing_managed_file_can_use_compose_defaults(managed_environment, monkeypatch):
    monkeypatch.setenv("RAG_TEST_MODE", "0")
    path = managed_environment.parent / "ks-rag-dev-db.env"
    path.write_text("POSTGRES_PASSWORD=synthetic-secret_123\n", encoding="utf-8")
    path.chmod(0o600)
    settings = load_managed_postgres(managed_environment.parent)
    assert settings.database == settings.username == "rag"


@pytest.mark.parametrize("defect", ["mode", "symlink", "namespace", "duplicate", "shell", "host", "profile"])
def test_managed_configuration_fails_closed(managed_environment, monkeypatch, defect):
    path = managed_environment
    content = path.read_text(encoding="utf-8")
    if defect == "mode":
        path.chmod(0o644)
    elif defect == "symlink":
        target = path.rename(path.with_suffix(".other"))
        path.symlink_to(target)
    elif defect == "namespace":
        path.write_text(content.replace(f"POSTGRES_DB={NAMESPACE}", "POSTGRES_DB=rag"), encoding="utf-8")
    elif defect == "duplicate":
        path.write_text(content + "POSTGRES_PASSWORD=another\n", encoding="utf-8")
    elif defect == "shell":
        path.write_text(content.replace("synthetic-secret_123", "$(synthetic-secret)"), encoding="utf-8")
    elif defect == "host":
        monkeypatch.setenv("RAG_POSTGRES_HOST", "postgresql://synthetic-secret@172.20.0.2")
    else:
        monkeypatch.setenv("RAG_TEST_POSTGRES_PROFILE", "ks-rag-dev-db.env")
    with pytest.raises(PostgresConfigurationError, match="invalid") as exc:
        load_managed_postgres(path.parent)
    assert "synthetic-secret" not in str(exc.value)


def test_migration_cli_does_not_display_driver_messages(monkeypatch, capsys):
    async def failing_upgrade(*args, **kwargs):
        raise RuntimeError("synthetic-secret in diagnostic")

    monkeypatch.setattr(migrate, "load_managed_postgres", lambda: None)
    monkeypatch.setattr(migrate, "upgrade", failing_upgrade)
    assert migrate.main([]) == 1
    assert capsys.readouterr().err == "PostgreSQL upgrade failed (RuntimeError).\n"


@pytest.mark.parametrize(("driver_error", "message"), [
    (asyncpg.InvalidPasswordError, "PostgreSQL authentication failed"),
    (OSError, "PostgreSQL connection failed"),
    (TimeoutError, "PostgreSQL connection timed out"),
])
def test_connection_error_drops_the_driver_message_and_traceback(monkeypatch, driver_error, message):
    sentinel = "synthetic_connection_diagnostic_password"

    async def failing_connect(**parameters):
        raise driver_error(f"driver exposed {parameters['password']}")

    monkeypatch.setattr(asyncpg, "connect", failing_connect)

    async def scenario():
        engine = PostgresSettings("127.0.0.1", "fixture", "fixture", sentinel).engine()
        try:
            with pytest.raises(PostgresConnectionError, match=message) as failure:
                async with engine.connect():
                    pytest.fail("connection should have failed")
            assert failure.value.__context__ is None
            assert sentinel not in "".join(traceback.format_exception(failure.value))
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_checkout_deadline_traceback_hides_credentials(tmp_path):
    sentinel = "synthetic_checkout_timeout_password"
    case = tmp_path / "test_stalled_connection.py"
    case.write_text("""\
import asyncio
import os

import asyncpg

from backend.app import postgres


def test_stalled_connection(monkeypatch):
    async def scenario():
        async def stall(reader, writer):
            try:
                await reader.read()
            finally:
                writer.close()

        server = await asyncio.start_server(stall, "127.0.0.1", 0)
        connect = asyncpg.connect

        async def connect_to_stall(**parameters):
            parameters["port"] = server.sockets[0].getsockname()[1]
            return await connect(**parameters)

        monkeypatch.setattr(asyncpg, "connect", connect_to_stall)
        monkeypatch.setattr(postgres, "ACQUIRE_TIMEOUT", 0.1)
        engine = postgres.PostgresSettings(
            "127.0.0.1", "fixture", "fixture", os.environ["TRACEBACK_SENTINEL"]
        ).engine()
        try:
            async with server, postgres.transaction(engine):
                raise AssertionError("unexpected connection")
        except TimeoutError as error:
            raise TimeoutError("checkout deadline reached") from error
        finally:
            await engine.dispose()

    asyncio.run(scenario())
""", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--tb=long", str(case)],
        env={**os.environ, "PYTEST_ADDOPTS": "", "TRACEBACK_SENTINEL": sentinel},
        text=True, capture_output=True, timeout=15,
    )
    diagnostic = result.stdout + result.stderr
    if sentinel in diagnostic:
        pytest.fail("the checkout timeout traceback exposed the synthetic password", pytrace=False)
    if result.returncode != 1 or "TimeoutError: checkout deadline reached" not in diagnostic:
        pytest.fail("expected checkout to fail with TimeoutError", pytrace=False)


def test_connection_cancellation_propagates_without_driver_frames(monkeypatch):
    async def scenario():
        started = asyncio.Event()

        async def stalled_driver(**parameters):
            started.set()
            await asyncio.sleep(10)

        monkeypatch.setattr(asyncpg, "connect", stalled_driver)
        engine = PostgresSettings("127.0.0.1", "fixture", "fixture", "synthetic_cancel_password").engine()

        async def checkout():
            async with engine.connect():
                pytest.fail("connection should have been cancelled")

        task = asyncio.create_task(checkout())
        try:
            await asyncio.wait_for(started.wait(), 2)
            task.cancel()
            with pytest.raises(asyncio.CancelledError) as failure:
                await task
            assert task.cancelled()
            assert "stalled_driver" not in "".join(traceback.format_exception(failure.value))
        finally:
            await engine.dispose()

    asyncio.run(scenario())
