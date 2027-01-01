"""Os testes da conta usam conexões de verdade.

A sessão comum dos testes desfaz tudo no fim, e esconderia o que um erro deixou de gravar.
"""

import logging
from collections.abc import AsyncIterator, Iterator

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from src.auth.links.service import create_invitation
from src.auth.models import Account, Link, LoginAttempt
from src.main import create_app
from tests.conftest import make_client, make_settings

EMAIL = "ana@example.com"
PASSWORD = "cinco trilhas na serra"  # noqa: S105 - inventada


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url, poolclass=NullPool)
    yield engine
    async with engine.begin() as connection:
        # As sessões somem com a conta
        for table in (Link, LoginAttempt, Account):
            await connection.execute(delete(table))
    await engine.dispose()


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Lê e grava direto nas tabelas, fora dos pedidos."""
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
async def app(database_url: str, engine: AsyncEngine) -> AsyncIterator[FastAPI]:
    app = create_app(make_settings(database_url=database_url))
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def web(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    """O app no navegador: todo pedido diz que vem do mesmo endereço."""
    async with make_client(app) as client:
        client.headers["Sec-Fetch-Site"] = "same-origin"
        yield client


@pytest.fixture(autouse=True)
def private(caplog: pytest.LogCaptureFixture) -> Iterator[list[str]]:
    """O que nunca pode aparecer no registro. O teste acrescenta cada código que criar."""
    caplog.set_level(logging.INFO)
    words = ["@example.com", PASSWORD]
    yield words
    found = [word for word in words if any(word in text for text in log_lines(caplog))]
    assert found == []


def log_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage() for when in ("setup", "call") for record in caplog.get_records(when)
    ]


@pytest.fixture
async def invitation(db: AsyncSession, private: list[str]) -> str:
    """O código de um convite novo, como vai depois do `#` no link."""
    return await invite(db, private)


async def invite(db: AsyncSession, private: list[str]) -> str:
    token = (await create_invitation(db)).token
    await db.commit()
    private.append(token)
    return token


def new_account(token: str, **changes: object) -> dict[str, object]:
    return {
        "token": token,
        "email": EMAIL,
        "password": PASSWORD,
        "privacyAccepted": True,
        "adultConfirmed": True,
        **changes,
    }


@pytest.fixture
async def account(web: httpx2.AsyncClient, invitation: str) -> str:
    """Uma conta de convidado. Devolve o e-mail."""
    assert (await web.post("/api/v1/accounts", json=new_account(invitation))).status_code == 204
    return EMAIL


async def sign_in(
    web: httpx2.AsyncClient, password: str = PASSWORD, email: str = EMAIL
) -> httpx2.Response:
    return await web.post("/api/v1/sessions", json={"email": email, "password": password})


@pytest.fixture
async def signed_in(web: httpx2.AsyncClient, account: str, private: list[str]) -> str:
    """Entra na conta. Devolve o código do cookie."""
    assert (await sign_in(web)).status_code == 204
    private.append(web.cookies["__Host-session"])
    return web.cookies["__Host-session"]


@pytest.fixture
async def other_device(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    async with make_client(app) as client:
        client.headers["Sec-Fetch-Site"] = "same-origin"
        yield client
