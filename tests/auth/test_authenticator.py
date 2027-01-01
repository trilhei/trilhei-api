from datetime import timedelta
from uuid import uuid7

import httpx2
import pyotp
import time_machine
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import commands
from src.auth.authenticator.codes import encrypt_key, find_step
from src.auth.models import Session
from tests.auth.conftest import AUTHENTICATOR, EMAIL, PASSWORD, ask_key, code_of, enter, sign_in
from tests.conftest import make_settings

ME = "/api/v1/accounts/me"
SESSIONS = "/api/v1/sessions"
WRONG = "uma senha bem errada"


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
    assert (await web.get(ME)).json() == {"email": owner, "role": "owner", "authenticatorOn": True}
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


def test_the_key_only_opens_with_its_account_and_secret(clock: time_machine.Traveller) -> None:
    account_id, key = uuid7(), pyotp.random_base32()
    stored = encrypt_key("secret", account_id, key)
    code = code_of(key)

    assert find_step("secret", account_id, stored, code, None) is not None
    assert find_step("secret", uuid7(), stored, code, None) is None
    assert find_step("another secret", account_id, stored, code, None) is None
