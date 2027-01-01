import asyncio
import json

import httpx2
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.constants import Role
from src.auth.models import Account, Link
from tests.auth.conftest import EMAIL, PASSWORD, invite, new_account

ACCOUNTS = "/api/v1/accounts"
LINK_CHECKS = "/api/v1/link-checks"
# `json=` não envia metade de um caractere, e um programa hostil envia
JSON = {"Content-Type": "application/json"}


async def count_accounts(db: AsyncSession) -> int | None:
    return await db.scalar(select(func.count()).select_from(Account))


def problems(response: httpx2.Response) -> list[tuple[str, str]]:
    return [(item["field"], item["code"]) for item in response.json()["errors"]]


async def test_creates_a_guest_with_the_protected_password(
    web: httpx2.AsyncClient, db: AsyncSession, invitation: str
) -> None:
    response = await web.post(ACCOUNTS, json=new_account(invitation, email=" Ana@Example.COM "))

    assert response.status_code == 204
    account = (await db.scalars(select(Account))).one()
    assert (account.email, account.role) == (EMAIL, Role.GUEST)
    assert account.password_hash is not None
    assert account.password_hash.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert account.privacy_accepted_at is not None
    assert account.adult_confirmed_at is not None


@pytest.mark.parametrize("field", ["privacyAccepted", "adultConfirmed"])
@pytest.mark.parametrize("value", [False, None])
async def test_conta_06_4_needs_both_confirmations_and_keeps_the_invitation(
    web: httpx2.AsyncClient, db: AsyncSession, invitation: str, field: str, value: bool | None
) -> None:
    body = new_account(invitation, **{field: value})
    if value is None:
        del body[field]

    response = await web.post(ACCOUNTS, json=body)

    assert response.status_code == 422
    assert [name for name, _ in problems(response)] == [f"body.{field}"]
    assert await count_accounts(db) == 0
    assert (await web.post(LINK_CHECKS, json={"token": invitation})).status_code == 200


async def test_the_same_invitation_twice_at_once_creates_one_account(
    web: httpx2.AsyncClient, db: AsyncSession, invitation: str
) -> None:
    bodies = [new_account(invitation, email=f"{name}@example.com") for name in "abcd"]

    responses = await asyncio.gather(*(web.post(ACCOUNTS, json=body) for body in bodies))

    assert sorted(item.status_code for item in responses) == [204, 404, 404, 404]
    assert await count_accounts(db) == 1


async def test_two_invitations_with_the_same_email_at_once(
    web: httpx2.AsyncClient, db: AsyncSession, private: list[str]
) -> None:
    tokens = [await invite(db, private) for _ in range(2)]

    responses = await asyncio.gather(
        *(web.post(ACCOUNTS, json=new_account(token)) for token in tokens)
    )

    assert sorted(item.status_code for item in responses) == [204, 409]
    assert await count_accounts(db) == 1


async def test_a_taken_email_keeps_the_invitation_only_five_times(
    web: httpx2.AsyncClient, db: AsyncSession, private: list[str]
) -> None:
    first, second = await invite(db, private), await invite(db, private)
    assert (await web.post(ACCOUNTS, json=new_account(first))).status_code == 204

    answers = [await web.post(ACCOUNTS, json=new_account(second)) for _ in range(6)]

    assert [item.status_code for item in answers] == [409] * 5 + [404]
    assert answers[0].json()["code"] == "email_taken"
    free = new_account(second, email="bia@example.com")
    assert (await web.post(ACCOUNTS, json=free)).status_code == 404


async def test_after_a_taken_email_another_one_works(
    web: httpx2.AsyncClient, db: AsyncSession, private: list[str]
) -> None:
    first, second = await invite(db, private), await invite(db, private)
    await web.post(ACCOUNTS, json=new_account(first))
    assert (await web.post(ACCOUNTS, json=new_account(second))).status_code == 409

    response = await web.post(ACCOUNTS, json=new_account(second, email="bia@example.com"))

    assert response.status_code == 204
    assert await db.scalar(select(func.count()).where(Link.used_at.is_(None))) == 0


@pytest.mark.parametrize(
    ("password", "code"),
    [
        ("a" * 7 + "1234567", "too_short"),
        ("abcdefgh" * 16 + "i", "too_long"),
        ("abcdabcdabcdabcd", "password_repeated"),
        ("cinco trilhas \ud800", "string_unicode"),
    ],
)
async def test_refuses_a_weak_password_and_says_why(
    web: httpx2.AsyncClient, db: AsyncSession, invitation: str, password: str, code: str
) -> None:
    body = new_account(invitation, password=password)

    response = await web.post(ACCOUNTS, content=json.dumps(body), headers=JSON)

    assert response.status_code == 422
    assert problems(response) == [("body.password", code)]
    assert password not in response.text
    assert await count_accounts(db) == 0


@pytest.mark.parametrize("password", ["ana.silva@example.com", " ANA.Silva@example.com"])
async def test_refuses_the_email_as_password_and_keeps_the_invitation(
    web: httpx2.AsyncClient, invitation: str, password: str
) -> None:
    body = new_account(invitation, email="ana.silva@example.com", password=password)

    response = await web.post(ACCOUNTS, json=body)

    assert (response.status_code, response.json()["code"]) == (422, "password_is_email")
    assert (await web.post(LINK_CHECKS, json={"token": invitation})).status_code == 200


@pytest.mark.parametrize("password", ["abcde" * 3, "é" * 124 + "abcd"])
async def test_accepts_passwords_at_the_limits(
    web: httpx2.AsyncClient, invitation: str, password: str
) -> None:
    response = await web.post(ACCOUNTS, json=new_account(invitation, password=password))

    assert response.status_code == 204


@pytest.mark.parametrize(
    "email",
    [
        "ana",
        "ana@x",
        "a na@x.co",
        "a@b@x.co",
        "a\x00@x.co",
        "\ud800@x.co",
        "a" * 250 + "@x.co",
        "\u0130" * 130 + "@x.co",
    ],
)
async def test_refuses_an_email_in_the_wrong_format(
    web: httpx2.AsyncClient, invitation: str, email: str
) -> None:
    body = json.dumps(new_account(invitation, email=email))

    response = await web.post(ACCOUNTS, content=body, headers=JSON)

    assert response.status_code == 422
    assert [name for name, _ in problems(response)] == ["body.email"]


async def test_hostile_text_is_only_text(
    web: httpx2.AsyncClient, db: AsyncSession, invitation: str
) -> None:
    email = "a';drop--table@example.com"

    assert (await web.post(ACCOUNTS, json=new_account(invitation, email=email))).status_code == 204
    assert (await db.scalars(select(Account.email))).all() == [email]


async def test_an_answer_never_repeats_what_was_sent(
    web: httpx2.AsyncClient, invitation: str
) -> None:
    response = await web.post(ACCOUNTS, json=new_account(invitation, role="owner"))

    assert response.status_code == 422
    assert not any(word in response.text for word in (EMAIL, PASSWORD, invitation))
