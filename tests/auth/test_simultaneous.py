"""Dois pedidos ao mesmo tempo, com a ordem forçada para o erro aparecer sempre."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from datetime import timedelta
from unittest.mock import patch
from uuid import UUID

import httpx2
import pytest
import time_machine
from sqlalchemy import delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import attempts, commands
from src.auth.links.service import create_password_link
from src.auth.models import Account, Link, Session
from src.auth.sessions import service as sessions
from tests.auth.conftest import (
    AUTHENTICATOR,
    EMAIL,
    PASSWORD,
    ask_key,
    code_of,
    enter,
    sign_in,
)
from tests.conftest import make_settings

CHANGES = "/api/v1/password-changes"
ME = "/api/v1/accounts/me"
SESSIONS = "/api/v1/sessions"
NEW = "outra senha bem comprida"


async def start_and_wait[T](
    db: AsyncSession, request: Coroutine[object, object, T]
) -> asyncio.Task[T]:
    """Começa o pedido e espera até ele parar em uma linha que `db` travou."""
    task = asyncio.create_task(request)
    waiting = text(
        "SELECT count(*) FROM pg_stat_activity"
        " WHERE datname = current_database() AND wait_event_type = 'Lock'"
    )
    for _ in range(300):
        # As estatísticas ficam paradas dentro de uma transação, se ninguém pedir de novo
        await db.execute(text("SELECT pg_stat_clear_snapshot()"))
        if await db.scalar(waiting):
            return task
        await asyncio.sleep(0.01)
    return pytest.fail("O pedido não esperou pela trava")


async def password_link(db: AsyncSession, private: list[str], email: str = EMAIL) -> str:
    account_id = (await db.scalars(select(Account.id).where(Account.email == email))).one()
    token = (await create_password_link(db, account_id)).token
    await db.commit()
    private.extend([token, NEW])
    return token


def after_the_count(
    action: Callable[[], Awaitable[httpx2.Response]],
) -> Callable[[AsyncSession, str], Awaitable[None]]:
    """Roda `action` uma vez, entre a contagem da tentativa e o resto do pedido."""
    original = attempts.count_attempt
    done = False

    async def count(session: AsyncSession, email_code: str) -> None:
        nonlocal done
        await original(session, email_code)
        if not done:
            done = True
            assert (await action()).is_success

    return count


async def test_conta_03_8_a_new_password_stops_who_is_turning_on_the_authenticator(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    owner: str,
    private: list[str],
) -> None:
    """Quem tinha a senha antiga ligaria o autenticador com a própria chave, e ficaria na conta."""
    await enter(web, None, owner)
    key = await ask_key(web, private)
    change = {"token": await password_link(db, private, owner), "password": NEW}

    with patch.object(
        attempts, "count_attempt", after_the_count(lambda: other_device.post(CHANGES, json=change))
    ):
        response = await web.put(AUTHENTICATOR, json={"code": code_of(key)})

    assert (response.status_code, response.json()["code"]) == (401, "no_session")
    assert "Set-Cookie" not in response.headers
    assert (await db.scalars(select(Account.authenticator_step))).all() == [None]


async def test_conta_03_7_ending_every_session_stops_who_is_turning_on_the_authenticator(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    clock: time_machine.Traveller,
    signed_in: str,
    private: list[str],
) -> None:
    await sign_in(other_device)
    key = await ask_key(web, private)

    with patch.object(
        attempts, "count_attempt", after_the_count(lambda: other_device.delete(SESSIONS))
    ):
        response = await web.put(AUTHENTICATOR, json={"code": code_of(key)})

    assert response.status_code == 401
    assert (await db.scalars(select(Account.authenticator_step))).all() == [None]


async def test_turning_on_waits_for_a_password_change(
    web: httpx2.AsyncClient,
    db: AsyncSession,
    clock: time_machine.Traveller,
    signed_in: str,
    private: list[str],
) -> None:
    key = await ask_key(web, private)
    await db.execute(update(Account).values(password_hash="changed"))  # noqa: S106
    await db.execute(delete(Session))

    request = await start_and_wait(db, web.put(AUTHENTICATOR, json={"code": code_of(key)}))
    await db.commit()

    assert (await request).status_code == 401


async def test_turning_on_uses_the_key_that_is_there_now(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    clock: time_machine.Traveller,
    signed_in: str,
    private: list[str],
) -> None:
    await sign_in(other_device)
    first = await ask_key(web, private)

    with patch.object(
        attempts,
        "count_attempt",
        after_the_count(lambda: other_device.post(AUTHENTICATOR, json={"password": PASSWORD})),
    ):
        response = await web.put(AUTHENTICATOR, json={"code": code_of(first)})

    assert response.status_code == 401


async def test_conta_03_9_a_code_waits_for_the_one_being_used(
    other_device: httpx2.AsyncClient, db: AsyncSession, key: str
) -> None:
    await db.execute(update(Account).values(authenticator_step=Account.authenticator_step + 1))

    request = await start_and_wait(db, enter(other_device, code_of(key)))
    await db.commit()

    assert (await request).status_code == 401


async def test_deleting_the_account_and_changing_the_password_do_not_block_each_other(
    web: httpx2.AsyncClient, db: AsyncSession, account: str, private: list[str]
) -> None:
    token = await password_link(db, private)
    await db.execute(select(Account.id).with_for_update())

    request = await start_and_wait(db, web.post(CHANGES, json={"token": token, "password": NEW}))
    await db.execute(delete(Account))
    await db.commit()

    assert (await request).status_code == 404


async def test_a_new_link_and_changing_the_password_do_not_block_each_other(
    database_url: str, db: AsyncSession, account: str, private: list[str]
) -> None:
    await password_link(db, private)
    settings = make_settings(database_url=database_url)
    await db.execute(select(Account.id).with_for_update())

    command = await start_and_wait(db, commands.run("create-password-link", settings, EMAIL))
    await db.execute(update(Link).values(used_at=text("now()")))
    await db.commit()

    assert "#" in await command


async def test_two_idle_devices_can_end_every_session_together(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    clock: time_machine.Traveller,
    signed_in: str,
) -> None:
    """Cada pedido grava o próprio último uso, e depois mexe na sessão do outro."""
    await sign_in(other_device)
    clock.shift(timedelta(hours=2))
    both_arrived = asyncio.Barrier(2)
    original = sessions.end_all_sessions

    async def end_together(session: AsyncSession, account_id: UUID) -> None:
        await both_arrived.wait()
        await original(session, account_id)

    with patch.object(sessions, "end_all_sessions", end_together):
        answers = await asyncio.gather(web.delete(SESSIONS), other_device.delete(SESSIONS))

    assert [item.status_code for item in answers] == [204, 204]


async def test_two_requests_at_once_write_the_last_use_once(
    web: httpx2.AsyncClient, db: AsyncSession, clock: time_machine.Traveller, signed_in: str
) -> None:
    clock.shift(timedelta(hours=2))
    other = (await db.scalars(select(Session.last_used_at))).one() + timedelta(minutes=119)
    await db.execute(update(Session).values(last_used_at=other))

    request = await start_and_wait(db, web.get(ME))
    await db.commit()

    assert (await request).status_code == 200
    assert (await db.scalars(select(Session.last_used_at))).all() == [other]
