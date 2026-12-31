import asyncio
import json
import re
from collections.abc import AsyncIterator, Callable, Coroutine
from uuid import UUID

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import DbSession, create_engine
from src.main import create_app
from tests.conftest import get_health, make_client, make_settings

ROW_ID = UUID("0198f0a0-0000-7000-8000-000000000001")

type Handler = Callable[[asyncio.StreamReader, asyncio.StreamWriter], Coroutine[None, None, None]]


async def count_rows(session: AsyncSession) -> int:
    rows: int = (await session.execute(text("SELECT count(*) FROM sample"))).scalar_one()
    return rows


async def test_api_02_1_health_answers_200(database_url: str) -> None:
    response = await get_health(database_url)

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_api_02_1_health_answers_503_without_database(
    client: httpx2.AsyncClient, log: pytest.LogCaptureFixture
) -> None:
    response = await client.get("/api/health")

    assert (response.status_code, response.json()["code"]) == (503, "database_unavailable")
    assert "hidden-password" not in response.text + log.text
    assert json.loads(log.messages[0])["error"] == "ConnectionRefusedError"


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

    @app.post("/save-and-wait")
    async def save_and_wait(db: DbSession) -> None:
        await db.execute(text("INSERT INTO sample (id) VALUES (:id)"), {"id": ROW_ID})
        await asyncio.sleep(30)

    @app.post("/save-and-lose-connection")
    async def save_and_lose_connection(db: DbSession) -> None:
        await db.execute(text("INSERT INTO sample (id) VALUES (:id)"), {"id": ROW_ID})
        # A própria conexão se encerra, como quando o banco reinicia
        await db.execute(text("SELECT pg_terminate_backend(pg_backend_pid())"))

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


async def test_a_lost_connection_answers_503_and_the_next_request_works(
    writer: httpx2.AsyncClient, session: AsyncSession
) -> None:
    assert (await writer.post("/save-and-lose-connection")).status_code == 503
    assert (await writer.get("/count")).json() == 0

    # O banco derruba as conexões paradas, e o próximo pedido abre outra sem falhar
    await session.execute(
        text(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle'"
            " AND datname = current_database() AND usename = current_user"
        )
    )
    assert (await writer.get("/count")).status_code == 200


async def test_a_database_error_points_to_our_line(
    writer: httpx2.AsyncClient, log: pytest.LogCaptureFixture
) -> None:
    assert (await writer.post("/fail-on-commit")).status_code == 500

    error = json.loads(log.messages[-1])["error"]
    assert re.fullmatch(r"IntegrityError \S+/src/database\.py:\d+", error)


async def test_a_request_cut_in_the_middle_saves_nothing(writer: httpx2.AsyncClient) -> None:
    request = asyncio.create_task(writer.post("/save-and-wait"))
    await asyncio.sleep(0.5)
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request

    assert (await writer.get("/count")).json() == 0


async def test_a_database_error_does_not_carry_the_values(database_url: str) -> None:
    engine = create_engine(make_settings(database_url=database_url))
    async with engine.connect() as connection:
        with pytest.raises(ProgrammingError) as error:
            await connection.execute(text("SELECT :title FROM missing"), {"title": "private"})
    await engine.dispose()

    assert "private" not in str(error.value)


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
