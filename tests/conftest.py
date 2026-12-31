from collections.abc import AsyncIterator

import httpx2
import pytest
from fastapi import FastAPI

from src.config import Environment, Settings
from src.main import create_app

UNUSED_DATABASE = "postgresql+asyncpg://nobody:hidden-password@localhost:1/none"


def make_settings(environment: Environment = Environment.TEST) -> Settings:
    return Settings.model_validate({"environment": environment, "database_url": UNUSED_DATABASE})


@pytest.fixture
def app() -> FastAPI:
    return create_app(make_settings())


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    transport = httpx2.ASGITransport(app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
