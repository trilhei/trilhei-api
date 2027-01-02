import asyncio
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
import time_machine
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import commands
from src.auth.constants import Role
from src.auth.models import Account, Link, LoginAttempt
from tests.auth.conftest import EMAIL, PASSWORD, new_account, sign_in
from tests.conftest import APP_URL, make_settings

CHANGES = "/api/v1/password-changes"
SESSIONS = "/api/v1/sessions"
OWNER = "dona@example.com"
NEW = "outra senha bem comprida"


class Commands:
    """Roda um comando como no terminal, e devolve o código do link."""

    def __init__(self, database_url: str, private: list[str]) -> None:
        self.settings = make_settings(database_url=database_url)
        self.private = private

    async def run(self, name: str, email: str) -> str:
        message = await commands.run(name, self.settings, email)
        link = next(word for word in message.split() if word.startswith("https://"))
        address, token = link.split("#")
        assert address == f"{APP_URL}/password"
        self.private.append(token)
        return token


@pytest.fixture
def terminal(database_url: str, private: list[str]) -> Commands:
    private.append(NEW)
    return Commands(database_url, private)


async def change(web: httpx2.AsyncClient, token: str, password: str = NEW) -> httpx2.Response:
    return await web.post(CHANGES, json={"token": token, "password": password})


async def test_create_owner_makes_an_account_without_a_password(
    web: httpx2.AsyncClient, db: AsyncSession, terminal: Commands
) -> None:
    token = await terminal.run("create-owner", " Dona@Example.com ")

    account = (await db.scalars(select(Account))).one()
    assert (account.email, account.role, account.password_hash) == (OWNER, Role.OWNER, None)
    check = await web.post("/api/v1/link-checks", json={"token": token})
    assert check.json() == {"kind": "password"}
    assert (await change(web, token)).status_code == 204
    assert (await sign_in(web, NEW, OWNER)).status_code == 204


async def test_create_owner_only_works_once(db: AsyncSession, terminal: Commands) -> None:
    await terminal.run("create-owner", OWNER)

    with pytest.raises(SystemExit, match="Já existe"):
        await terminal.run("create-owner", "outra@example.com")

    assert await db.scalar(select(func.count()).select_from(Account)) == 1


async def test_create_owner_refuses_the_email_of_a_guest(account: str, terminal: Commands) -> None:
    with pytest.raises(SystemExit, match="Já existe"):
        await terminal.run("create-owner", account)


@pytest.mark.parametrize("name", ["create-owner", "create-password-link"])
async def test_commands_refuse_a_wrong_email(terminal: Commands, name: str) -> None:
    with pytest.raises(SystemExit, match="E-mail"):
        await terminal.run(name, "dona")


async def test_a_password_link_needs_an_account(terminal: Commands) -> None:
    with pytest.raises(SystemExit, match="Não há conta"):
        await terminal.run("create-password-link", "ninguem@example.com")


async def test_conta_06_5_lasts_one_hour(
    web: httpx2.AsyncClient, account: str, terminal: Commands
) -> None:
    token = await terminal.run("create-password-link", account)
    now = datetime.now(UTC)

    with time_machine.travel(now + timedelta(minutes=61)):
        assert (await change(web, token)).status_code == 404
    with time_machine.travel(now + timedelta(minutes=59)):
        assert (await change(web, token)).status_code == 204


async def test_conta_06_5_works_once_even_with_two_requests_at_once(
    web: httpx2.AsyncClient, account: str, terminal: Commands
) -> None:
    token = await terminal.run("create-password-link", account)

    answers = await asyncio.gather(*(change(web, token) for _ in range(3)))

    assert sorted(item.status_code for item in answers) == [204, 404, 404]
    assert (await change(web, token)).json()["code"] == "invalid_link"


async def test_conta_06_5_a_new_link_replaces_the_previous_one(
    web: httpx2.AsyncClient, account: str, terminal: Commands
) -> None:
    first = await terminal.run("create-password-link", account)
    second = await terminal.run("create-password-link", account)

    assert (await change(web, first)).status_code == 404
    assert (await change(web, second)).status_code == 204


async def test_conta_03_8_changes_the_password_and_ends_everything_else(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    signed_in: str,
    terminal: Commands,
) -> None:
    for _ in range(6):
        waiting = await sign_in(other_device, "uma senha bem errada")
    assert waiting.status_code == 429
    token = await terminal.run("create-password-link", EMAIL)

    assert (await change(other_device, token)).status_code == 204

    assert (await web.get(SESSIONS)).status_code == 401
    assert await db.scalar(select(func.count()).select_from(LoginAttempt)) == 0
    assert (await sign_in(other_device, PASSWORD)).status_code == 401
    assert (await sign_in(other_device, NEW)).status_code == 204


async def test_changing_the_password_does_not_sign_in(
    web: httpx2.AsyncClient, account: str, terminal: Commands
) -> None:
    response = await change(web, await terminal.run("create-password-link", account))

    assert "Set-Cookie" not in response.headers


@pytest.mark.parametrize(
    ("password", "code"),
    [("curta", "invalid_request"), ("ana@example.com", "password_is_email")],
)
async def test_a_refused_password_keeps_the_link(
    web: httpx2.AsyncClient, account: str, terminal: Commands, password: str, code: str
) -> None:
    token = await terminal.run("create-password-link", account)

    refused = await change(web, token, password)

    assert (refused.status_code, refused.json()["code"]) == (422, code)
    assert (await change(web, token)).status_code == 204


async def test_an_invitation_does_not_change_a_password(
    web: httpx2.AsyncClient, account: str, db: AsyncSession, terminal: Commands
) -> None:
    message = await commands.run("create-invitation", terminal.settings)
    invitation = message.split("#")[1].strip()
    terminal.private.append(invitation)
    password_link = await terminal.run("create-password-link", account)

    first = await change(web, invitation)
    second = await web.post(
        "/api/v1/accounts", json=new_account(password_link, email="bia@example.com")
    )

    assert first.status_code == second.status_code == 404
    assert first.json()["code"] == second.json()["code"] == "invalid_link"
    assert await db.scalar(select(func.count()).where(Link.used_at.is_(None))) == 2
