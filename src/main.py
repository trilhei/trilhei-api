from fastapi import FastAPI

from src import api
from src.body_limit import BodyLimit
from src.config import Environment, Settings
from src.exceptions import add_exception_handlers
from src.observability import RequestLog
from src.schemas import Problem

MAX_BODY_SIZE = 1024 * 1024


def create_app(settings: Settings) -> FastAPI:
    is_production = settings.environment is Environment.PRODUCTION
    app = FastAPI(
        title="Trilhei API",
        # Sem o endereço do OpenAPI, as páginas /docs e /redoc também fecham
        openapi_url=None if is_production else "/openapi.json",
        responses={"default": {"model": Problem, "description": "Error"}},
    )
    app.state.settings = settings
    app.include_router(api.router)
    add_exception_handlers(app)
    # A última camada adicionada fica por fora: o registro também vê o corpo recusado
    app.add_middleware(BodyLimit, max_size=MAX_BODY_SIZE)
    app.add_middleware(RequestLog)
    return app
