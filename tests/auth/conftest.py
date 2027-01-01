"""Os testes da conta usam conexões de verdade.

A sessão comum dos testes desfaz tudo no fim, e esconderia o que um erro deixou de gravar.
"""

import logging
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime

import httpx2
import pyotp
import pytest
import time_machine
from fastapi import FastAPI
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from src.auth.constants import Role
from src.auth.links.service import create_invitation
from src.auth.models import Account, Link, LoginAttempt
from src.auth.passwords import hash_password
from src.main import create_app
from tests.conftest import make_client, make_settings

EMAIL = "ana@example.com"
PASSWORD = "cinco trilhas na serra"  # noqa: S105 - inventada
OWNER = "dona@example.com"
AUTHENTICATOR = "/api/v1/accounts/me/authenticator"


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


@pytest.fixture
def clock() -> Iterator[time_machine.Traveller]:
    """Relógio parado no começo de um intervalo de código, para o teste escolher quando ele anda."""
    start = datetime.now(UTC).timestamp() // 30 * 30 + 1
    with time_machine.travel(start, tick=False) as coordinates:
        yield coordinates


CODES: list[str] = []


@pytest.fixture(autouse=True)
def private_codes(private: list[str]) -> Iterator[None]:
    """Os códigos também não podem aparecer no registro."""
    CODES.clear()
    yield
    private.extend(CODES)


def code_of(key: str, *, steps: int = 0) -> str:
    CODES.append(pyotp.TOTP(key).at(datetime.now(UTC), counter_offset=steps))
    return CODES[-1]


async def enter(
    web: httpx2.AsyncClient, code: str | None, email: str = EMAIL, password: str = PASSWORD
) -> httpx2.Response:
    return await web.post(
        "/api/v1/sessions", json={"email": email, "password": password, "code": code}
    )


async def ask_key(web: httpx2.AsyncClient, private: list[str]) -> str:
    response = await web.post(AUTHENTICATOR, json={"password": PASSWORD})
    assert response.status_code == 200
    key: str = response.json()["key"]
    private.append(key)
    return key


@pytest.fixture
async def key(
    clock: time_machine.Traveller, web: httpx2.AsyncClient, signed_in: str, private: list[str]
) -> str:
    """Liga o autenticador da conta, e avança até um código que ainda não foi usado."""
    key = await ask_key(web, private)
    assert (await web.put(AUTHENTICATOR, json={"code": code_of(key)})).status_code == 204
    clock.shift(30)
    return key


@pytest.fixture
async def owner(clock: time_machine.Traveller, db: AsyncSession) -> str:
    password_hash = await hash_password(PASSWORD)
    db.add(Account(email=OWNER, role=Role.OWNER, password_hash=password_hash))
    await db.commit()
    return OWNER
