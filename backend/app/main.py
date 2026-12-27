import asyncio
import logging
import os
from types import SimpleNamespace
from contextlib import AsyncExitStack, asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .identity.admin import AdminUsers
from .identity.api import IdentityHeaders, router as identity_router
from .identity.crypto import NativeBudget, Unavailable
from .identity.entry import AccountEntry
from .identity.service import Identity
from .identity.teams import AdminTeams
from .identity.transport import load_identity_settings
from .model_registry import capacity
from .model_registry.custody import OperatorKeys
from .model_registry.endpoints import EndpointRegistry
from .model_registry.gateway import ModelGateway
from .model_registry.models import ModelConfiguration
from .model_registry.pools import ModelRegistry
from .model_registry.runtime_migration import R1_SCHEMA
from .postgres import PostgresConfigurationError, dispose, load_managed_postgres, transaction
from .schema import migration_config, schema_head, schema_ready


def create_app(*, settings_loader=load_managed_postgres, config_loader=migration_config,
               identity_loader=load_identity_settings, credential_loader=OperatorKeys.from_environment) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.postgres = app.state.identity = None
        try:
            settings = settings_loader()
        except PostgresConfigurationError as exc:
            logging.getLogger(__name__).warning("%s", exc)
            yield
            return
        head = schema_head(config_loader())
        engine = settings.engine()
        app.state.postgres = (engine, head)
        budget = None
        runtime = AsyncExitStack()
        try:
            try:
                policy, path, times = identity_loader()
                budget = NativeBudget(path, browser=True)
                service = Identity(engine, head, budget, times)
                entry = AccountEntry(service)
                keys = credential_loader()
                queue = None
                if head == R1_SCHEMA:
                    listener = settings.engine(pool_size=1)
                    runtime.push_async_callback(dispose, listener)
                    queue = await runtime.enter_async_context(capacity.CapacityQueue(engine, listener, capacity.configured_caps).started())
                app.state.identity = SimpleNamespace(policy=policy, service=service, entry=entry, admin=AdminUsers(entry),
                                                     teams=AdminTeams(entry), registry=ModelRegistry(entry),
                                                     endpoints=EndpointRegistry(entry, keys),
                                                     model_gateway=ModelGateway(entry, keys, managed_capacity=queue) if queue is not None else None,
                                                     models=ModelConfiguration(entry), inflight=0)
            except (Unavailable, OSError):
                logging.getLogger(__name__).info("identity unavailable: profile or runtime not enabled")
            if os.environ.get('RAG_R1_SERVING_CHECK'):
                from .model_registry.preview_probe import startup_probe
                await startup_probe(app.state.identity)
            yield
        finally:
            app.state.postgres = app.state.identity = None
            try:
                await runtime.aclose()
                if budget is not None:
                    await budget.close()
            finally:
                await dispose(engine)

    app = FastAPI(
        title="Knowledge & Research Platform — development environment",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
        redirect_slashes=False,
    )
    app.include_router(identity_router)

    app.add_middleware(IdentityHeaders)

    @app.get("/api/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/readyz")
    async def readyz(request: Request) -> JSONResponse:
        postgres = getattr(request.app.state, "postgres", None)
        ready = False
        if postgres is not None:
            engine, head = postgres
            try:
                async with asyncio.timeout(3):
                    async with transaction(engine) as connection:
                        ready = await schema_ready(connection, head)
            except (TimeoutError, OSError, SQLAlchemyError, asyncpg.PostgresError, asyncpg.InterfaceError):
                ready = False
        return JSONResponse(
            {"status": "ready" if ready else "unavailable"},
            status_code=200 if ready else 503,
            headers={"Cache-Control": "no-store"},
        )

    return app


app = create_app()
