import asyncio
import logging
from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .postgres import PostgresConfigurationError, dispose, load_managed_postgres, transaction
from .schema import migration_config, schema_head, schema_ready


def create_app(*, settings_loader=load_managed_postgres, config_loader=migration_config) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.postgres = None
        try:
            settings = settings_loader()
        except PostgresConfigurationError as exc:
            logging.getLogger(__name__).warning("%s", exc)
            yield
            return
        head = schema_head(config_loader())
        engine = settings.engine()
        app.state.postgres = (engine, head)
        try:
            yield
        finally:
            app.state.postgres = None
            await dispose(engine)

    app = FastAPI(
        title="Knowledge & Research Platform — development environment",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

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
