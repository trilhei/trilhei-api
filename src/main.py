from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src import api
from src.body_limit import BodyLimit
from src.config import Environment, Settings
from src.database import check_database, create_engine
from src.exceptions import add_exception_handlers
from src.observability import RequestLog
from src.schemas import Health, Problem

MAX_BODY_SIZE = 1024 * 1024


def create_app(settings: Settings) -> FastAPI:
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    is_production = settings.environment is Environment.PRODUCTION
    app = FastAPI(
        title="Trilhei API",
        lifespan=lifespan,
        # Sem o endereço do OpenAPI, as páginas /docs e /redoc também fecham
        openapi_url=None if is_production else "/openapi.json",
        responses={"default": {"model": Problem, "description": "Error"}},
    )
    app.state.settings = settings
    app.state.engine = engine

    # Fora de /api/v1, porque quem o chama é a hospedagem, e ele não muda com o contrato
    @app.get("/api/health")
    async def health() -> Health:
        await check_database(engine, settings.database_timeout)
        return Health()

    app.include_router(api.router)
    if settings.accounts_enabled:
        app.include_router(api.accounts_router)
    add_exception_handlers(app)
    # A última camada adicionada fica por fora: o registro também vê o corpo recusado
    app.add_middleware(BodyLimit, max_size=MAX_BODY_SIZE)
    app.add_middleware(RequestLog)
    return app
