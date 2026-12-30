import asyncio
import time
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager
from uuid import UUID

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import make_url, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import DbSession
from src.main import create_app
from tests.conftest import make_client, make_settings

ROW_ID = UUID("0198f0a0-0000-7000-8000-000000000001")

type Handler = Callable[[asyncio.StreamReader, asyncio.StreamWriter], Coroutine[None, None, None]]


async def count_rows(session: AsyncSession) -> int:
    rows: int = (await session.execute(text("SELECT count(*) FROM sample"))).scalar_one()
    return rows


@asynccontextmanager
async def fake_database(url: str, handler: Handler) -> AsyncIterator[str]:
    """Porta que fica no lugar do banco, para imitar um que demora ou não responde."""
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    yield make_url(url).set(host="127.0.0.1", port=port).render_as_string(hide_password=False)
    server.close()
    server.close_clients()


async def get_health(database_url: str, database_timeout: float = 10) -> httpx2.Response:
    settings = make_settings(database_url=database_url, database_timeout=database_timeout)
    app = create_app(settings)
    async with app.router.lifespan_context(app), make_client(app) as client:
        return await client.get("/api/health")


async def test_api_02_1_health_answers_200(database_url: str) -> None:
    response = await get_health(database_url)

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_api_02_1_health_answers_503_without_database(client: httpx2.AsyncClient) -> None:
    response = await client.get("/api/health")

    assert (response.status_code, response.json()["code"]) == (503, "database_unavailable")
    assert "hidden-password" not in response.text


async def test_gives_up_on_a_silent_database(database_url: str) -> None:
    async def never_answer(_: asyncio.StreamReader, __: asyncio.StreamWriter) -> None:
        await asyncio.sleep(30)

    start = time.perf_counter()
    async with fake_database(database_url, never_answer) as url:
        response = await get_health(url, database_timeout=1)

    assert response.status_code == 503
    assert time.perf_counter() - start < 3


async def test_waits_for_a_sleeping_database(database_url: str) -> None:
    real = make_url(database_url)

    async def copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
        writer.close()

    async def wake_up_slowly(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await asyncio.sleep(2)
        database_reader, database_writer = await asyncio.open_connection(real.host, real.port)
        await asyncio.gather(copy(reader, database_writer), copy(database_reader, writer))

    async with fake_database(database_url, wake_up_slowly) as url:
        response = await get_health(url)

    assert response.status_code == 200


@pytest.fixture
async def writer(database_url: str) -> AsyncIterator[httpx2.AsyncClient]:
    """Rotas de exemplo que gravam de verdade, sem a sessão que desfaz."""
    app = create_app(make_settings(database_url=database_url))

    @app.post("/save-and-fail")
    async def save_and_fail(db: DbSession) -> None:
        await db.execute(text("INSERT INTO sample (id) VALUES (:id)"), {"id": ROW_ID})
        raise RuntimeError

    @app.post("/save")
    async def save(db: DbSession) -> None:
        await db.execute(text("INSERT INTO sample (id) VALUES (:id)"), {"id": ROW_ID})

    @app.post("/fail-on-commit")
    async def fail_on_commit(db: DbSession) -> None:
        # A regra adiada só é conferida no commit, depois que a rota já terminou
        await db.execute(
            text(
                "CREATE TEMP TABLE late (id int UNIQUE DEFERRABLE INITIALLY DEFERRED)"
                " ON COMMIT DROP"
            )
        )
        await db.execute(text("INSERT INTO late VALUES (1), (1)"))

    @app.get("/count")
    async def count(db: DbSession) -> int:
        return await count_rows(db)

    @app.delete("/clear")
    async def clear(db: DbSession) -> None:
        await db.execute(text("DELETE FROM sample"))

    async with app.router.lifespan_context(app), make_client(app) as client:
        yield client
        await client.delete("/clear")


async def test_a_failed_request_saves_nothing(writer: httpx2.AsyncClient) -> None:
    assert (await writer.post("/save-and-fail")).status_code == 500
    assert (await writer.get("/count")).json() == 0

    assert (await writer.post("/save")).status_code == 200
    assert (await writer.get("/count")).json() == 1


async def test_success_is_only_answered_after_the_commit(writer: httpx2.AsyncClient) -> None:
    assert (await writer.post("/fail-on-commit")).status_code == 500


async def test_any_route_answers_503_without_database(
    app: FastAPI, client: httpx2.AsyncClient
) -> None:
    @app.get("/uses-database")
    async def uses_database(db: DbSession) -> None: ...

    response = await client.get("/uses-database")

    assert (response.status_code, response.json()["code"]) == (503, "database_unavailable")


@pytest.mark.parametrize(
    "command",
    [
        "CREATE TABLE other (id int)",
        "ALTER TABLE sample ADD COLUMN title text",
        "DROP TABLE sample",
        "TRUNCATE sample",
    ],
)
async def test_api_user_cannot_change_the_format(session: AsyncSession, command: str) -> None:
    with pytest.raises(ProgrammingError, match=r"permission denied|must be owner"):
        await session.execute(text(command))


@pytest.mark.parametrize("run", ["first", "second"])
async def test_each_test_undoes_what_it_saved(
    database_app: FastAPI, client: httpx2.AsyncClient, session: AsyncSession, run: str
) -> None:
    @database_app.post("/save")
    async def save(db: DbSession) -> None:
        await db.execute(text("INSERT INTO sample (id) VALUES (:id)"), {"id": ROW_ID})
        await db.commit()

    assert (await client.post("/save")).status_code == 200, run
    assert await count_rows(session) == 1
