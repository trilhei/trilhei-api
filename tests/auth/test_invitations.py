import asyncio
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
import time_machine
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from src.auth import commands
from src.auth.constants import LinkKind, Role
from src.auth.exceptions import GuestLimitError
from src.auth.links.service import create_invitation
from src.auth.models import Account, Link
from tests.auth.conftest import invite, new_account
from tests.conftest import APP_URL, make_settings


async def check(web: httpx2.AsyncClient, token: str) -> httpx2.Response:
    return await web.post("/api/v1/link-checks", json={"token": token})


def without_request_id(response: httpx2.Response) -> tuple[int, dict[str, object]]:
    return response.status_code, {k: v for k, v in response.json().items() if k != "requestId"}


async def add_guests(db: AsyncSession, count: int) -> None:
    now = datetime.now(UTC)
    for number in range(count):
        db.add(
            Account(
                email=f"guest{number}@example.com",
                role=Role.GUEST,
                password_hash="x",  # noqa: S106 - não é uma senha
                privacy_accepted_at=now,
                adult_confirmed_at=now,
            )
        )
    await db.commit()


async def test_conta_06_1_the_command_shows_a_link_that_lasts_seven_days(
    database_url: str, web: httpx2.AsyncClient, db: AsyncSession, private: list[str]
) -> None:
    before = datetime.now(UTC)
    message = await commands.run("create-invitation", make_settings(database_url=database_url))
    link = next(word for word in message.split() if word.startswith("https://"))
    address, token = link.split("#")
    private.append(token)

    assert address == f"{APP_URL}/invite"
    assert (await check(web, token)).json() == {"kind": "invitation"}
    expires_at = (await db.scalars(select(Link.expires_at))).one()
    assert timedelta(0) <= expires_at - before - timedelta(days=7) < timedelta(minutes=1)


async def test_conta_06_1_works_until_the_seventh_day(
    web: httpx2.AsyncClient, invitation: str
) -> None:
    now = datetime.now(UTC)
    with time_machine.travel(now + timedelta(days=7, minutes=-1)):
        assert (await check(web, invitation)).status_code == 200
    with time_machine.travel(now + timedelta(days=7, minutes=1)):
        assert (await check(web, invitation)).status_code == 404


async def test_conta_06_6_the_database_only_has_the_hash(db: AsyncSession, invitation: str) -> None:
    row = (await db.execute(text("SELECT to_jsonb(links)::text FROM links"))).scalar_one()

    assert invitation not in row
    assert invitation.encode().hex() not in row


async def test_conta_06_2_expired_used_and_invented_look_the_same(
    web: httpx2.AsyncClient, db: AsyncSession, private: list[str]
) -> None:
    used, expired = await invite(db, private), await invite(db, private)
    assert (await web.post("/api/v1/accounts", json=new_account(used))).status_code == 204
    now = datetime.now(UTC)
    await db.execute(
        update(Link).where(Link.used_at.is_(None)).values(expires_at=now - timedelta(seconds=1))
    )
    await db.commit()

    answers = [without_request_id(await check(web, token)) for token in (used, expired, "invented")]
    creations = [
        without_request_id(
            await web.post("/api/v1/accounts", json=new_account(token, email="bia@example.com"))
        )
        for token in (used, expired, "invented")
    ]

    assert answers[0][0] == 404
    assert answers[0][1]["code"] == "invalid_link"
    assert answers == [answers[0]] * 3
    assert creations == answers
    assert await db.scalar(select(func.count()).select_from(Account)) == 1


async def test_conta_06_3_guests_and_open_invitations_share_ten_places(
    db: AsyncSession, private: list[str]
) -> None:
    await add_guests(db, 7)
    for _ in range(3):
        await invite(db, private)

    with pytest.raises(GuestLimitError):
        await create_invitation(db)


async def test_conta_06_3_an_expired_invitation_frees_the_place(
    db: AsyncSession, private: list[str]
) -> None:
    await add_guests(db, 9)
    await invite(db, private)

    with time_machine.travel(datetime.now(UTC) + timedelta(days=8)):
        assert (await create_invitation(db)).token


async def test_conta_06_3_the_responsible_person_does_not_take_a_place(db: AsyncSession) -> None:
    await add_guests(db, 9)
    db.add(Account(email="dona@example.com", role=Role.OWNER))
    await db.flush()

    assert (await create_invitation(db)).token


async def test_conta_06_3_commands_together_never_pass_ten(
    db: AsyncSession, engine: AsyncEngine
) -> None:
    await add_guests(db, 8)

    async def run() -> bool:
        async with AsyncSession(engine) as session:
            try:
                await create_invitation(session)
                await asyncio.sleep(0.05)
                await session.commit()
            except GuestLimitError:
                return False
            return True

    results = await asyncio.gather(*(run() for _ in range(6)))

    assert sum(results) == 2


async def test_conta_06_3_the_command_explains_the_limit(
    database_url: str, db: AsyncSession
) -> None:
    await add_guests(db, 10)

    with pytest.raises(SystemExit, match="10"):
        await commands.run("create-invitation", make_settings(database_url=database_url))


async def test_the_command_stops_when_accounts_are_off(database_url: str) -> None:
    settings = make_settings(database_url=database_url, accounts_enabled=False)

    with pytest.raises(SystemExit, match="ACCOUNTS_ENABLED"):
        await commands.run("create-invitation", settings)


async def test_a_password_link_does_not_create_an_account(
    web: httpx2.AsyncClient, db: AsyncSession, invitation: str
) -> None:
    await db.execute(update(Link).values(kind=LinkKind.PASSWORD))
    await db.commit()

    response = await web.post("/api/v1/accounts", json=new_account(invitation))

    assert response.status_code == 404
