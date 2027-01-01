from datetime import UTC, datetime, timedelta
from uuid import uuid7

import httpx2
import pytest
import time_machine
from fastapi import FastAPI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Link, Session
from tests.auth.conftest import invite, new_account, sign_in
from tests.conftest import make_client

SESSIONS = "/api/v1/sessions"
CHROME = (
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/143.0.0.0 Mobile Safari/537.36"
)


async def use(client: httpx2.AsyncClient, token: str) -> httpx2.Response:
    """Usa um cookie copiado."""
    client.cookies.clear()
    return await client.get(SESSIONS, headers={"Cookie": f"__Host-session={token}"})


async def test_without_a_cookie_answers_401(web: httpx2.AsyncClient) -> None:
    response = await web.get(SESSIONS)

    assert (response.status_code, response.json()["code"]) == (401, "no_session")


@pytest.mark.parametrize("token", ["invented", '"', "x" * 5000])
async def test_an_invented_cookie_answers_401(web: httpx2.AsyncClient, token: str) -> None:
    assert (await use(web, token)).status_code == 401


async def test_lists_the_open_sessions_and_marks_this_one(
    web: httpx2.AsyncClient, other_device: httpx2.AsyncClient, signed_in: str
) -> None:
    other_device.headers["User-Agent"] = CHROME
    await sign_in(other_device)

    sessions = (await web.get(SESSIONS)).json()["sessions"]

    assert [item["current"] for item in sessions] == [False, True]
    assert sessions[0]["browser"] == "Chrome on Android"
    assert set(sessions[0]) == {"id", "browser", "createdAt", "lastUsedAt", "current"}
    assert sessions[0]["createdAt"].endswith("Z")


async def test_conta_03_6_a_copied_cookie_stops_after_signing_out(
    web: httpx2.AsyncClient, other_device: httpx2.AsyncClient, signed_in: str
) -> None:
    assert (await use(other_device, signed_in)).status_code == 200

    response = await web.delete(f"{SESSIONS}/current")

    assert response.status_code == 204
    assert "__Host-session" not in web.cookies
    assert "Secure" in response.headers["Set-Cookie"]
    assert (await use(other_device, signed_in)).status_code == 401


async def test_conta_03_7_ends_every_session(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    app: FastAPI,
    db: AsyncSession,
    signed_in: str,
    private: list[str],
) -> None:
    await sign_in(other_device)
    assert (await web.post("/api/v1/accounts", json=_bia(await invite(db, private)))).is_success
    bia = make_client(app)
    bia.headers["Sec-Fetch-Site"] = "same-origin"
    await sign_in(bia, email="bia@example.com")

    assert (await web.delete(SESSIONS)).status_code == 204

    assert (await use(web, signed_in)).status_code == 401
    assert (await other_device.get(SESSIONS)).status_code == 401
    assert (await bia.get(SESSIONS)).status_code == 200


def _bia(token: str) -> dict[str, object]:
    return new_account(token, email="bia@example.com")


async def test_ends_one_session(
    web: httpx2.AsyncClient, other_device: httpx2.AsyncClient, signed_in: str
) -> None:
    await sign_in(other_device)
    other = (await web.get(SESSIONS)).json()["sessions"][0]

    assert (await web.delete(f"{SESSIONS}/{other['id']}")).status_code == 204

    assert (await other_device.get(SESSIONS)).status_code == 401
    assert (await web.get(SESSIONS)).status_code == 200


async def test_the_session_of_another_account_does_not_exist(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    signed_in: str,
    private: list[str],
) -> None:
    await web.post("/api/v1/accounts", json=_bia(await invite(db, private)))
    await sign_in(other_device, email="bia@example.com")
    hers = (await other_device.get(SESSIONS)).json()["sessions"][0]["id"]

    foreign = await web.delete(f"{SESSIONS}/{hers}")
    invented = await web.delete(f"{SESSIONS}/{uuid7()}")

    assert (foreign.status_code, invented.status_code) == (404, 404)
    assert foreign.json()["code"] == invented.json()["code"] == "session_not_found"
    assert (await other_device.get(SESSIONS)).status_code == 200


async def test_conta_03_11_ends_after_seven_days_without_use(
    web: httpx2.AsyncClient, signed_in: str
) -> None:
    now = datetime.now(UTC)
    with time_machine.travel(now + timedelta(days=6, hours=23)):
        assert (await use(web, signed_in)).status_code == 200
    with time_machine.travel(now + timedelta(days=13, hours=22)):
        assert (await use(web, signed_in)).status_code == 200
    with time_machine.travel(now + timedelta(days=21)):
        assert (await use(web, signed_in)).status_code == 401


async def test_conta_03_11_ends_after_thirty_days_even_in_use(
    web: httpx2.AsyncClient, signed_in: str
) -> None:
    now = datetime.now(UTC)
    for day in (6, 12, 18, 24, 29):
        with time_machine.travel(now + timedelta(days=day)):
            assert (await use(web, signed_in)).status_code == 200
    with time_machine.travel(now + timedelta(days=30, minutes=1)):
        assert (await use(web, signed_in)).status_code == 401


async def test_conta_03_11_the_next_sign_in_of_anyone_clears_the_expired(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    signed_in: str,
    private: list[str],
) -> None:
    await web.post("/api/v1/accounts", json=_bia(await invite(db, private)))

    with time_machine.travel(datetime.now(UTC) + timedelta(days=8)):
        assert (await sign_in(other_device, email="bia@example.com")).status_code == 204

    assert await db.scalar(select(func.count()).select_from(Session)) == 1


async def test_does_not_list_an_expired_session(
    web: httpx2.AsyncClient, other_device: httpx2.AsyncClient, signed_in: str
) -> None:
    now = datetime.now(UTC)
    await sign_in(other_device)
    with time_machine.travel(now + timedelta(days=5)):
        await web.get(SESSIONS)
    with time_machine.travel(now + timedelta(days=8)):
        sessions = (await web.get(SESSIONS)).json()["sessions"]

    assert [item["current"] for item in sessions] == [True]


async def test_the_next_sign_in_clears_old_links_and_limited_sessions(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    account: str,
    owner: str,
    clock: time_machine.Traveller,
    private: list[str],
) -> None:
    await sign_in(web, email=owner)
    clock.shift(timedelta(minutes=11))
    await sign_in(other_device)
    assert await db.scalar(select(func.count()).select_from(Session)) == 1

    await invite(db, private)
    clock.shift(timedelta(days=7, minutes=1))
    await sign_in(other_device)

    assert await db.scalar(select(func.count()).select_from(Link)) == 0


async def test_the_last_use_is_written_once_an_hour(
    web: httpx2.AsyncClient, db: AsyncSession, signed_in: str
) -> None:
    async def last_use() -> datetime:
        value = (await db.scalars(select(Session.last_used_at))).one()
        await db.rollback()
        return value

    first = await last_use()
    with time_machine.travel(first + timedelta(minutes=59)):
        await web.get(SESSIONS)
    assert await last_use() == first

    with time_machine.travel(first + timedelta(minutes=61), tick=False) as clock:
        await web.get(SESSIONS)
        second = await last_use()
        clock.shift(60)
        await web.get(SESSIONS)

    assert second == first + timedelta(minutes=61)
    assert await last_use() == second
