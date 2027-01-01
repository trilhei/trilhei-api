import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid7

import httpx2
import pyotp
import pytest
import time_machine
from cryptography.exceptions import InvalidTag
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import commands
from src.auth.authenticator.codes import decrypt_key, encrypt_key
from src.auth.constants import Role
from src.auth.models import Account, Session
from src.auth.passwords import hash_password
from tests.auth.conftest import EMAIL, PASSWORD, sign_in
from tests.conftest import make_settings

AUTHENTICATOR = "/api/v1/accounts/me/authenticator"
ME = "/api/v1/accounts/me"
SESSIONS = "/api/v1/sessions"
OWNER = "dona@example.com"
WRONG = "uma senha bem errada"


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
    return await web.post(SESSIONS, json={"email": email, "password": password, "code": code})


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


async def test_shows_the_key_and_a_link_for_the_application(
    web: httpx2.AsyncClient, signed_in: str, private: list[str]
) -> None:
    response = await web.post(AUTHENTICATOR, json={"password": PASSWORD})

    body = response.json()
    private.append(body["key"])
    assert len(body["key"]) == 32
    parsed = pyotp.parse_uri(body["uri"])
    assert (parsed.secret, parsed.issuer, parsed.name) == (body["key"], "Trilhei", EMAIL)


async def test_turns_on_with_the_right_code(web: httpx2.AsyncClient, key: str) -> None:
    assert (await web.get(ME)).json() == {
        "email": EMAIL,
        "role": "guest",
        "authenticatorOn": True,
    }


async def test_a_wrong_password_or_code_keeps_it_off_and_counts(
    web: httpx2.AsyncClient,
    clock: time_machine.Traveller,
    signed_in: str,
    private: list[str],
) -> None:
    refused = await web.post(AUTHENTICATOR, json={"password": WRONG})
    assert (refused.status_code, refused.json()["code"]) == (401, "wrong_credentials")
    key = await ask_key(web, private)

    errors = [await web.put(AUTHENTICATOR, json={"code": "000000"}) for _ in range(5)]
    waiting = await web.put(AUTHENTICATOR, json={"code": code_of(key)})

    assert [item.status_code for item in errors] == [401] * 5
    assert waiting.status_code == 429
    assert (await web.get(ME)).json()["authenticatorOn"] is False


async def test_another_key_is_refused_when_it_is_on(web: httpx2.AsyncClient, key: str) -> None:
    again = await web.post(AUTHENTICATOR, json={"password": PASSWORD})
    confirm = await web.put(AUTHENTICATOR, json={"code": code_of(key)})

    assert (again.status_code, confirm.status_code) == (409, 409)
    assert again.json()["code"] == confirm.json()["code"] == "authenticator_already_on"


async def test_a_code_without_a_key_is_refused(web: httpx2.AsyncClient, signed_in: str) -> None:
    response = await web.put(AUTHENTICATOR, json={"code": "123456"})

    assert (response.status_code, response.json()["code"]) == (409, "authenticator_without_key")


async def test_asking_again_before_turning_on_replaces_the_key(
    web: httpx2.AsyncClient,
    clock: time_machine.Traveller,
    signed_in: str,
    private: list[str],
) -> None:
    first, second = await ask_key(web, private), await ask_key(web, private)

    assert (await web.put(AUTHENTICATOR, json={"code": code_of(first)})).status_code == 401
    assert (await web.put(AUTHENTICATOR, json={"code": code_of(second)})).status_code == 204


async def test_conta_03_2_a_wrong_or_missing_code_looks_like_a_wrong_password(
    other_device: httpx2.AsyncClient, key: str
) -> None:
    answers = [
        await enter(other_device, None),
        await enter(other_device, ""),
        await enter(other_device, "000000"),
        await enter(other_device, code_of(key), password=WRONG),
    ]

    assert [(item.status_code, item.json()["code"]) for item in answers] == [
        (401, "wrong_credentials")
    ] * 4
    assert (await enter(other_device, code_of(key))).status_code == 204


@pytest.mark.parametrize(("steps", "status"), [(-2, 401), (-1, 401), (0, 204), (1, 204), (2, 401)])
async def test_accepts_the_codes_around_now(
    other_device: httpx2.AsyncClient, key: str, steps: int, status: int
) -> None:
    # O de antes deste já foi usado para ligar
    assert (await enter(other_device, code_of(key, steps=steps))).status_code == status


async def test_accepts_the_previous_code_if_it_was_not_used(
    clock: time_machine.Traveller, other_device: httpx2.AsyncClient, key: str
) -> None:
    clock.shift(30)

    assert (await enter(other_device, code_of(key, steps=-1))).status_code == 204


async def test_accepts_the_code_with_a_space_in_the_middle(
    other_device: httpx2.AsyncClient, key: str
) -> None:
    code = code_of(key)

    assert (await enter(other_device, f"{code[:3]} {code[3:]}")).status_code == 204


@pytest.mark.parametrize(
    "code", ["12345", "abcdef", "1234567", "\uff11\uff12\uff13\uff14\uff15\uff16"]
)
async def test_refuses_a_code_in_the_wrong_format(web: httpx2.AsyncClient, code: str) -> None:
    assert (await enter(web, code)).status_code == 422


async def test_conta_03_9_a_code_works_once(
    clock: time_machine.Traveller, other_device: httpx2.AsyncClient, key: str
) -> None:
    code, newer = code_of(key), code_of(key, steps=1)

    assert (await enter(other_device, code)).status_code == 204
    assert (await enter(other_device, code)).status_code == 401
    assert (await enter(other_device, newer)).status_code == 204
    assert (await enter(other_device, code)).status_code == 401


async def test_conta_03_9_a_code_works_once_even_with_requests_at_once(
    other_device: httpx2.AsyncClient, key: str
) -> None:
    code = code_of(key)

    answers = await asyncio.gather(*(enter(other_device, code) for _ in range(4)))

    assert sorted(item.status_code for item in answers) == [204, 401, 401, 401]


async def test_conta_03_10_without_it_the_owner_can_only_turn_it_on(
    clock: time_machine.Traveller,
    web: httpx2.AsyncClient,
    db: AsyncSession,
    owner: str,
    private: list[str],
) -> None:
    assert (await enter(web, None, owner)).status_code == 204
    limited = web.cookies["__Host-session"]
    private.append(limited)
    refused = [await web.get(ME), await web.get(SESSIONS), await web.delete(SESSIONS)]
    assert [(item.status_code, item.json()["code"]) for item in refused] == [
        (403, "authenticator_required")
    ] * 3

    key = await ask_key(web, private)
    assert (await web.put(AUTHENTICATOR, json={"code": code_of(key)})).status_code == 204

    assert web.cookies["__Host-session"] != limited
    assert (await web.get(ME)).json() == {"email": OWNER, "role": "owner", "authenticatorOn": True}
    assert await db.scalar(select(func.count()).select_from(Session)) == 1


async def test_conta_03_10_the_limited_session_lasts_ten_minutes(
    clock: time_machine.Traveller, web: httpx2.AsyncClient, owner: str
) -> None:
    await enter(web, None, owner)
    clock.shift(timedelta(minutes=9, seconds=59))
    assert (await web.get(ME)).status_code == 403
    clock.shift(timedelta(seconds=2))

    assert (await web.get(ME)).status_code == 401
    assert (await web.post(AUTHENTICATOR, json={"password": PASSWORD})).status_code == 401


async def test_with_it_on_the_owner_enters_normally(
    clock: time_machine.Traveller, web: httpx2.AsyncClient, owner: str, private: list[str]
) -> None:
    await enter(web, None, owner)
    key = await ask_key(web, private)
    await web.put(AUTHENTICATOR, json={"code": code_of(key)})
    clock.shift(30)

    assert (await enter(web, code_of(key), owner)).status_code == 204
    assert (await web.get(ME)).status_code == 200


async def test_the_key_is_stored_encrypted(db: AsyncSession, key: str) -> None:
    row: str = (await db.scalars(text("SELECT to_jsonb(accounts)::text FROM accounts"))).one()

    assert key not in row
    assert key.encode().hex() not in row
    assert pyotp.TOTP(key).byte_secret().hex() not in row


async def test_the_command_turns_it_off_and_ends_the_sessions(
    web: httpx2.AsyncClient, database_url: str, key: str
) -> None:
    settings = make_settings(database_url=database_url)

    message = await commands.run("disable-authenticator", settings, EMAIL)

    assert "desligado" in message
    assert (await web.get(ME)).status_code == 401
    assert (await sign_in(web)).status_code == 204
    assert (await web.get(ME)).json()["authenticatorOn"] is False


def test_the_key_of_an_account_does_not_open_in_another() -> None:
    account_id, other_id = uuid7(), uuid7()
    stored = encrypt_key("secret", account_id, "KEY")

    assert decrypt_key("secret", account_id, stored) == "KEY"
    with pytest.raises(InvalidTag):
        decrypt_key("secret", other_id, stored)
    with pytest.raises(InvalidTag):
        decrypt_key("another secret", account_id, stored)
