"""Quanto a API espera por um banco que demora, ou que parou de responder."""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import make_url, text

from src.config import Settings
from src.database import DbSession
from src.main import create_app
from tests.conftest import get_health, make_client, make_settings

type Handler = Callable[[asyncio.StreamReader, asyncio.StreamWriter], Coroutine[None, None, None]]


@asynccontextmanager
async def fake_database(url: str, handler: Handler) -> AsyncIterator[str]:
    """Porta que fica no lugar do banco, para imitar um que demora ou não responde."""
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    yield make_url(url).set(host="127.0.0.1", port=port).render_as_string(hide_password=False)
    server.close()
    server.close_clients()


def forward(url: str, silent: asyncio.Event, delay: float = 0) -> Handler:
    """Repassa tudo ao banco de verdade, até o evento ser ligado."""
    real = make_url(url)

    async def copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while data := await reader.read(65536):
            if not silent.is_set():
                writer.write(data)
                await writer.drain()
        writer.close()

    async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await asyncio.sleep(delay)
        database_reader, database_writer = await asyncio.open_connection(real.host, real.port)
        await asyncio.gather(copy(reader, database_writer), copy(database_reader, writer))

    return handler


async def test_gives_up_on_a_silent_database(database_url: str) -> None:
    async def never_answer(_: asyncio.StreamReader, __: asyncio.StreamWriter) -> None:
        await asyncio.sleep(30)

    start = time.perf_counter()
    async with fake_database(database_url, never_answer) as url:
        response = await get_health(url, database_timeout=1)

    assert response.status_code == 503
    assert time.perf_counter() - start < 3


async def test_gives_up_when_the_database_goes_silent_during_a_request(
    database_url: str, log: pytest.LogCaptureFixture
) -> None:
    silent = asyncio.Event()
    async with fake_database(database_url, forward(database_url, silent)) as url:
        app = create_app(make_settings(database_url=url, database_timeout=1))

        @app.get("/silent")
        async def go_silent(db: DbSession) -> None:
            silent.set()
            await db.execute(text("SELECT 1"))

        async with app.router.lifespan_context(app), make_client(app) as client:
            start = time.perf_counter()
            response = await asyncio.wait_for(client.get("/silent"), 10)

    assert (response.status_code, response.json()["code"]) == (503, "database_unavailable")
    # 1 segundo da consulta e até 2 para fechar a conexão
    assert time.perf_counter() - start < 4
    assert json.loads(log.messages[0])["error"] == "TimeoutError"


async def test_the_default_limit_is_10_seconds_with_the_closing() -> None:
    assert Settings.model_fields["database_timeout"].default + 2 == 10


async def test_waits_for_a_sleeping_database(database_url: str) -> None:
    handler = forward(database_url, asyncio.Event(), delay=2)
    async with fake_database(database_url, handler) as url:
        response = await get_health(url)

    assert response.status_code == 200
