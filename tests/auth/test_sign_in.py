import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import httpx2
import pytest
import time_machine
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import passwords
from src.auth.constants import Role
from src.auth.models import Account, LoginAttempt
from tests.auth.conftest import EMAIL, PASSWORD, sign_in

SESSIONS = "/api/v1/sessions"
WRONG = "uma senha bem errada"


def without_request_id(response: httpx2.Response) -> tuple[int, dict[str, object]]:
    return response.status_code, {k: v for k, v in response.json().items() if k != "requestId"}


def counting_verify(calls: list[str]) -> Callable[[str, str], bool]:
    original = passwords.HASHER.verify

    def verify(password: str, stored: str) -> bool:
        calls.append(stored)
        return original(password, stored)

    return verify


async def test_conta_03_1_signs_in_with_a_protected_cookie(
    web: httpx2.AsyncClient, account: str
) -> None:
    response = await sign_in(web, email=" ANA@example.com ")

    assert response.status_code == 204
    cookie = response.headers["Set-Cookie"]
    name, *attributes = cookie.split("; ")
    assert name.startswith("__Host-session=")
    assert sorted(item.lower() for item in attributes) == [
        "httponly",
        "max-age=2592000",
        "path=/",
        "samesite=strict",
        "secure",
    ]
    assert (await web.get(SESSIONS)).status_code == 200


async def test_conta_03_2_wrong_password_and_unknown_email_look_the_same(
    web: httpx2.AsyncClient, db: AsyncSession, account: str
) -> None:
    db.add(Account(email="dona@example.com", role=Role.OWNER))
    await db.commit()
    calls: list[str] = []

    with patch.object(passwords.HASHER, "verify", counting_verify(calls)):
        answers = [
            await sign_in(web, WRONG),
            await sign_in(web, PASSWORD, "ninguem@example.com"),
            await sign_in(web, PASSWORD, "dona@example.com"),
        ]

    assert answers[0].status_code == 401
    assert answers[0].json()["code"] == "wrong_credentials"
    assert [without_request_id(item) for item in answers] == [without_request_id(answers[0])] * 3
    assert not any("Set-Cookie" in item.headers for item in answers)
    # A conferência acontece nos três casos, e a demora não mostra quem tem conta
    assert len(calls) == 3


async def test_the_fake_password_costs_the_same_as_a_real_one() -> None:
    _, newer = passwords.HASHER.verify_and_update("qualquer", passwords.FAKE_HASH)
    real = passwords.HASHER.hash("qualquer")

    assert newer is None
    assert passwords.FAKE_HASH.split("$")[:4] == real.split("$")[:4]


@pytest.mark.parametrize("email", [EMAIL, "ninguem@example.com"])
async def test_conta_03_3_waits_after_five_errors(
    web: httpx2.AsyncClient, account: str, email: str
) -> None:
    now = datetime.now(UTC)
    with time_machine.travel(now, tick=False):
        errors = [(await sign_in(web, WRONG, email)).status_code for _ in range(5)]
        waiting = await sign_in(web, PASSWORD, email)

    assert errors == [401] * 5
    assert waiting.status_code == 429
    assert waiting.json()["code"] == "too_many_attempts"
    assert waiting.headers["Retry-After"] == "60"


async def test_conta_03_3_the_wait_doubles_up_to_fifteen_minutes(
    web: httpx2.AsyncClient, account: str
) -> None:
    now = datetime.now(UTC)
    with time_machine.travel(now, tick=False) as clock:
        for _ in range(4):
            await sign_in(web, WRONG)
        waits = []
        for _ in range(7):
            assert (await sign_in(web, WRONG)).status_code == 401
            seconds = int((await sign_in(web, WRONG)).headers["Retry-After"])
            waits.append(seconds)
            clock.shift(seconds - 1)
            assert (await sign_in(web)).status_code == 429
            clock.shift(1)

        assert waits == [60, 120, 240, 480, 900, 900, 900]
        assert (await sign_in(web)).status_code == 204


async def test_conta_03_3_signing_in_clears_the_errors(
    web: httpx2.AsyncClient, db: AsyncSession, account: str
) -> None:
    for _ in range(4):
        await sign_in(web, WRONG)
    assert (await sign_in(web)).status_code == 204

    assert await db.scalar(select(func.count()).select_from(LoginAttempt)) == 0
    assert [(await sign_in(web, WRONG)).status_code for _ in range(5)] == [401] * 5


async def test_twenty_attempts_at_once_check_the_password_five_times(
    web: httpx2.AsyncClient, account: str
) -> None:
    calls: list[str] = []
    with patch.object(passwords.HASHER, "verify", counting_verify(calls)):
        answers = await asyncio.gather(*(sign_in(web, WRONG) for _ in range(20)))

    assert sorted(item.status_code for item in answers) == [401] * 5 + [429] * 15
    assert len(calls) == 5


async def test_conta_03_4_an_open_session_works_during_the_wait(
    web: httpx2.AsyncClient, other_device: httpx2.AsyncClient, signed_in: str
) -> None:
    for _ in range(6):
        last = await sign_in(other_device, WRONG)

    assert last.status_code == 429
    assert (await web.get(SESSIONS)).status_code == 200


async def test_conta_03_5_the_tables_only_have_hashes(
    web: httpx2.AsyncClient, db: AsyncSession, signed_in: str
) -> None:
    await sign_in(web, WRONG)
    sessions = (await db.scalars(text("SELECT to_jsonb(sessions)::text FROM sessions"))).all()
    attempts = await db.scalars(text("SELECT to_jsonb(login_attempts)::text FROM login_attempts"))
    accounts = (await db.scalars(text("SELECT to_jsonb(accounts)::text FROM accounts"))).all()

    assert sessions
    assert not any(signed_in in row for row in sessions)
    assert not any(EMAIL in row or "example" in row for row in attempts.all())
    assert not any(PASSWORD in row for row in accounts)


async def test_attempts_older_than_a_day_leave_at_the_next_sign_in(
    web: httpx2.AsyncClient, db: AsyncSession, account: str
) -> None:
    await sign_in(web, WRONG, "ninguem@example.com")
    await sign_in(web, WRONG, "outra@example.com")
    one = await db.scalar(select(LoginAttempt.email_code).limit(1))
    await db.execute(
        update(LoginAttempt)
        .where(LoginAttempt.email_code == one)
        .values(updated_at=datetime.now(UTC) - timedelta(days=1, minutes=1))
    )
    await db.commit()

    await sign_in(web)

    left = (await db.scalars(select(LoginAttempt.email_code))).all()
    assert len(left) == 1
    assert one not in left


async def test_a_password_changed_in_the_middle_does_not_open_a_session(
    web: httpx2.AsyncClient, db: AsyncSession, account: str
) -> None:
    original = passwords.verify_password

    async def verify_and_change(password: str, stored: str | None) -> bool:
        right = await original(password, stored)
        await db.execute(update(Account).values(password_hash="changed"))  # noqa: S106
        await db.commit()
        return right

    with patch.object(passwords, "verify_password", verify_and_change):
        response = await sign_in(web)

    assert response.status_code == 401
    assert "Set-Cookie" not in response.headers


async def test_refuses_half_a_character_without_an_error(
    web: httpx2.AsyncClient, account: str
) -> None:
    body = '{"email": "ana@example.com", "password": "\\ud800"}'

    response = await web.post(SESSIONS, content=body, headers={"Content-Type": "application/json"})

    assert response.status_code == 422


async def test_signing_in_again_ends_the_session_of_this_browser(
    web: httpx2.AsyncClient, signed_in: str
) -> None:
    await sign_in(web)

    assert web.cookies["__Host-session"] != signed_in
    assert len((await web.get(SESSIONS)).json()["sessions"]) == 1
