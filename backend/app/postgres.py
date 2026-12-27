"""PostgreSQL connection ownership for the managed control plane."""

import asyncio
import os
import re
import stat
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field
from ipaddress import IPv4Address
from pathlib import Path

import asyncpg
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool


ROOT = Path(__file__).resolve().parents[2]
POOL_SIZE = 4
ACQUIRE_TIMEOUT = 3.0
DISPOSE_TIMEOUT = 10.0


class PostgresConfigurationError(RuntimeError):
    pass


class PostgresConnectionError(ConnectionError):
    pass


@dataclass(frozen=True)
class PostgresSettings:
    host: str
    database: str
    username: str
    password: str = field(repr=False)
    isolated_test: bool = False

    def engine(self, *, migration: bool = False, pool_size: int = POOL_SIZE) -> AsyncEngine:
        async def open_connection() -> asyncpg.Connection:
            try:
                return await asyncpg.connect(
                    user=self.username, password=self.password, host=self.host, port=5432,
                    database=self.database, timeout=2, command_timeout=65 if migration else 10, ssl=False,
                )
            except asyncio.CancelledError:
                # Preserve cancellation and timeout translation without the driver frames.
                failure = asyncio.CancelledError()
            except asyncpg.InvalidPasswordError:
                failure = PostgresConnectionError("PostgreSQL authentication failed")
            except TimeoutError:
                failure = PostgresConnectionError("PostgreSQL connection timed out")
            except (asyncpg.PostgresError, asyncpg.InterfaceError, OSError):
                failure = PostgresConnectionError("PostgreSQL connection failed")
            # Driver frames can expose connection parameters in failure reports.
            raise failure

        options = (
            {"poolclass": NullPool} if migration else
            {"pool_size": pool_size, "max_overflow": 0, "pool_timeout": 2, "pool_pre_ping": True}
        )
        return create_async_engine(
            "postgresql+asyncpg://", async_creator=open_connection,
            hide_parameters=True, isolation_level="READ COMMITTED",
            **options,
        )


def load_managed_postgres(runtime: Path = ROOT / ".runtime") -> PostgresSettings:
    """Load only the selected project's credentials, inside the backend process."""
    host = os.environ.get("RAG_POSTGRES_HOST")
    mode = os.environ.get("RAG_TEST_MODE")
    if not host or os.environ.get("RAG_DEV_MODE") != "1" or mode not in {"0", "1"}:
        raise PostgresConfigurationError("managed PostgreSQL configuration is missing")
    filename = "ks-rag-dev-db.env"
    if mode == "1":
        filename = os.environ.get("RAG_TEST_POSTGRES_PROFILE", "")
        if not re.fullmatch(r"ks-rag-test-app-[0-9a-f]{32}\.env", filename):
            raise PostgresConfigurationError("managed PostgreSQL configuration is invalid (test profile)")
    try:
        address = str(IPv4Address(host))
        fd = os.open(runtime / filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, encoding="utf-8") as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
                raise PostgresConfigurationError("managed PostgreSQL configuration is invalid (file type, owner or mode)")
            content = file.read(4097)
        if len(content) > 4096:
            raise ValueError
        values = {}
        for line in content.splitlines():
            key, _, value = line.partition("=")
            if key in {"POSTGRES_USER", "POSTGRES_DB", "POSTGRES_PASSWORD"}:
                if key in values or not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
                    raise PostgresConfigurationError("managed PostgreSQL configuration is invalid (entry format)")
                values[key] = value
        if "POSTGRES_PASSWORD" not in values:
            raise PostgresConfigurationError("managed PostgreSQL configuration is invalid (missing password)")
        if mode == "1":
            namespace = "s012_" + filename.removeprefix("ks-rag-test-app-").removesuffix(".env")
            if values.get("POSTGRES_USER") != namespace or values.get("POSTGRES_DB") != namespace:
                raise PostgresConfigurationError("managed PostgreSQL configuration is invalid (test namespace)")
        # Match the Compose defaults for existing managed files. The verified
        # container and selected credential file define the project boundary.
        return PostgresSettings(
            address, values.get("POSTGRES_DB", "rag"), values.get("POSTGRES_USER", "rag"),
            values["POSTGRES_PASSWORD"], isolated_test=mode == "1",
        )
    except OSError:
        raise PostgresConfigurationError("managed PostgreSQL configuration is invalid (file access)") from None
    except ValueError:
        raise PostgresConfigurationError("managed PostgreSQL configuration is invalid") from None


@asynccontextmanager
async def transaction(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    """One caller owns the transaction. Let errors escape or use a savepoint."""
    async with AsyncExitStack() as stack:
        async with asyncio.timeout(ACQUIRE_TIMEOUT):
            connection = await stack.enter_async_context(engine.connect())
        async with connection.begin():
            yield connection


async def dispose(engine: AsyncEngine) -> None:
    # ASGI has drained request scopes before lifespan teardown.
    async with asyncio.timeout(DISPOSE_TIMEOUT):
        await engine.dispose()
