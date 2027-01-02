import logging
from collections.abc import AsyncIterator

import httpx2
import pytest
from alembic import command
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from src.config import Environment, Settings
from src.database import get_db
from src.main import create_app
from tests.database import TestUrls, alembic_config, recreate_database, url_for

# Pelo número, porque `localhost` também pode ser IPv6, e o erro de cada caso tem outro nome
UNUSED_DATABASE = "postgresql+asyncpg://nobody:hidden-password@127.0.0.1:1/none"

APP_URL = "https://app.test"


def make_settings(
    environment: Environment = Environment.TEST,
    database_url: str = UNUSED_DATABASE,
    database_timeout: float = 10,
    accounts_enabled: bool = True,
    app_secret: str = "only-for-tests-and-long-enough-to-pass",  # noqa: S107 - inventado
) -> Settings:
    return Settings.model_validate(
        {
            "environment": environment,
            "database_url": database_url,
            "database_timeout": database_timeout,
            "accounts_enabled": accounts_enabled,
            "app_url": APP_URL,
            "app_secret": app_secret,
        }
    )


def make_client(app: FastAPI) -> httpx2.AsyncClient:
    # Em https, porque o cliente só devolve um cookie `Secure` assim
    return httpx2.AsyncClient(transport=httpx2.ASGITransport(app), base_url=APP_URL)


async def get_health(database_url: str, database_timeout: float = 10) -> httpx2.Response:
    settings = make_settings(database_url=database_url, database_timeout=database_timeout)
    app = create_app(settings)
    async with app.router.lifespan_context(app), make_client(app) as client:
        return await client.get("/api/health")


@pytest.fixture
def app() -> FastAPI:
    """Aplicação sem banco. O teste que grava usa `database_url` ou `session`."""
    return create_app(make_settings())


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    async with make_client(app) as client:
        yield client


@pytest.fixture
def log(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO, logger="trilhei")
    return caplog


@pytest.fixture(scope="session")
def database_url() -> str:
    """Banco novo a cada execução, já migrado, com o usuário que só lê e grava."""
    owner_url = recreate_database("trilhei_test")
    command.upgrade(alembic_config(owner_url, with_sample=True), "heads")
    return url_for(TestUrls().database_url, "trilhei_test")


@pytest.fixture
async def session(database_url: str) -> AsyncIterator[AsyncSession]:
    """Sessão que desfaz tudo no fim do teste, mesmo depois de um commit."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def database_app(app: FastAPI, session: AsyncSession) -> FastAPI:
    """Aplicação em que todo pedido usa a sessão do teste."""
    app.dependency_overrides[get_db] = lambda: session
    return app
