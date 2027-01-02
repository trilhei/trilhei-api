"""O código do autenticador ao entrar."""

import asyncio

import httpx2
import pytest
import time_machine
from sqlalchemy.ext.asyncio import AsyncEngine

from src.main import create_app
from tests.auth.conftest import code_of, enter
from tests.conftest import make_client, make_settings

WRONG = "uma senha bem errada"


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


async def test_another_app_secret_looks_like_a_wrong_code(
    database_url: str, engine: AsyncEngine, key: str
) -> None:
    """Um erro 500 só com a senha certa diria a um invasor que ele a acertou."""
    app = create_app(make_settings(database_url=database_url, app_secret="y" * 40))
    async with app.router.lifespan_context(app), make_client(app) as client:
        client.headers["Sec-Fetch-Site"] = "same-origin"
        answers = [
            await enter(client, code_of(key)),
            await enter(client, code_of(key), password=WRONG),
        ]

    assert [(item.status_code, item.json()["code"]) for item in answers] == [
        (401, "wrong_credentials")
    ] * 2
