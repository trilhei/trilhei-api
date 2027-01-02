"""Uma conta devolve a conexão no meio do pedido, e pega outra depois."""

from unittest.mock import patch

import httpx2
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from src.auth import attempts, passwords
from src.main import create_app
from tests.auth.conftest import sign_in
from tests.conftest import make_client, make_settings


async def test_checking_a_password_does_not_hold_a_connection(
    web: httpx2.AsyncClient, app: FastAPI, account: str
) -> None:
    """A fila das senhas ocuparia todas as conexões, e o servidor inteiro esperaria por ela."""
    in_use: list[str] = []
    original = passwords.verify_password

    async def verify(password: str, stored: str | None) -> bool:
        in_use.append(app.state.engine.pool.status())
        return await original(password, stored)

    with patch.object(passwords, "verify_password", verify):
        assert (await sign_in(web)).status_code == 204

    assert "Current Checked out connections: 0" in in_use[0]


async def test_without_a_free_connection_in_the_middle_answers_503(
    database_url: str, account: str
) -> None:
    app = create_app(make_settings(database_url=database_url, database_timeout=0.5))
    original = attempts.count_attempt
    taken: list[AsyncConnection] = []

    async def count_and_take_all(session: AsyncSession, email_code: str) -> None:
        await original(session, email_code)
        taken.extend([await app.state.engine.connect() for _ in range(15)])

    async with app.router.lifespan_context(app), make_client(app) as client:
        client.headers["Sec-Fetch-Site"] = "same-origin"
        with patch.object(attempts, "count_attempt", count_and_take_all):
            response = await sign_in(client)
        for connection in taken:
            await connection.close()

    assert (response.status_code, response.json()["code"]) == (503, "database_unavailable")
