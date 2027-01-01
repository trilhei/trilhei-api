from datetime import UTC, datetime, timedelta

import httpx2
import pyotp
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Account
from src.models import Base
from tests.auth.conftest import EMAIL, PASSWORD, invite, new_account, sign_in

ME = "/api/v1/accounts/me"
DELETION = f"{ME}/deletion"
WRONG = "uma senha bem errada"

# O nome de cada coluna da conta na exportação, ou o motivo de ela ficar fora.
# Uma coluna nova falha aqui até alguém decidir
EXPORTED = {
    "email": "email",
    "role": "role",
    "created_at": "createdAt",
    "privacy_accepted_at": "privacyAcceptedAt",
    "adult_confirmed_at": "adultConfirmedAt",
    "authenticator_step": "authenticatorOn",
}
COLUMNS_LEFT_OUT = {
    "id": "é um número interno, sem informação sobre a pessoa",
    "password_hash": "é segredo",
    "authenticator_key": "é segredo",
}
# O mesmo para as tabelas ligadas à conta
TABLES_LEFT_OUT = {
    "sessions": "a pessoa as vê na lista de aparelhos, e cada uma leva um segredo",
    "links": "só tem o hash de um link que vence em 1 hora",
}


def tables_of_an_account() -> set[str]:
    """As tabelas ligadas à conta, direto ou por outra tabela."""
    found = {"accounts"}
    while new := {
        table.name
        for table in Base.metadata.tables.values()
        for key in table.foreign_keys
        if key.column.table.name in found and table.name not in found
    }:
        found |= new
    return found - {"accounts"}


async def count_rows(db: AsyncSession, table: str) -> int:
    await db.rollback()
    query = select(func.count()).select_from(Base.metadata.tables[table])
    return await db.scalar(query) or 0


async def test_conta_04_1_exports_what_the_server_has(
    web: httpx2.AsyncClient, signed_in: str
) -> None:
    response = await web.get(f"{ME}/export")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == set(EXPORTED.values())
    assert (body["email"], body["role"], body["authenticatorOn"]) == (EMAIL, "guest", False)
    for name in ("createdAt", "privacyAcceptedAt", "adultConfirmedAt"):
        age = datetime.now(UTC) - datetime.fromisoformat(body[name])
        assert abs(age) < timedelta(minutes=1)


def test_every_column_of_the_account_is_exported_or_has_a_reason() -> None:
    columns = {column.name for column in Account.__table__.columns}

    assert columns == EXPORTED.keys() | COLUMNS_LEFT_OUT.keys()


def test_every_table_of_the_account_is_exported_or_has_a_reason() -> None:
    assert tables_of_an_account() == TABLES_LEFT_OUT.keys()


async def test_conta_04_2_a_wrong_password_keeps_the_account_and_counts(
    web: httpx2.AsyncClient, signed_in: str
) -> None:
    errors = [await web.post(DELETION, json={"password": WRONG}) for _ in range(5)]
    waiting = await web.post(DELETION, json={"password": PASSWORD})

    assert [(item.status_code, item.json()["code"]) for item in errors] == [
        (401, "wrong_credentials")
    ] * 5
    assert waiting.status_code == 429
    assert (await web.get(ME)).status_code == 200


async def test_conta_04_3_deletes_everything_of_the_account(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    signed_in: str,
    private: list[str],
) -> None:
    await sign_in(other_device, WRONG)
    await db.execute(
        text(
            "INSERT INTO links (id, kind, account_id, token_hash, expires_at)"
            " SELECT uuidv7(), 'password', id, 'hash', now() + interval '1 hour' FROM accounts"
        )
    )
    await db.commit()
    tables = tables_of_an_account() | {"accounts", "login_attempts"}
    # Sem uma linha em cada tabela, o fim do teste não provaria nada
    linked = "SELECT count(*) FROM links WHERE account_id IS NOT NULL"
    assert all([await count_rows(db, table) for table in tables])

    response = await web.post(DELETION, json={"password": PASSWORD})

    assert response.status_code == 204
    assert "__Host-session" not in web.cookies
    for table in tables - {"links"}:
        assert await count_rows(db, table) == 0, table
    assert await db.scalar(text(linked)) == 0
    assert (await sign_in(web)).status_code == 401
    # O e-mail volta a ficar livre
    again = await web.post("/api/v1/accounts", json=new_account(await invite(db, private)))
    assert again.status_code == 204


async def test_conta_04_3_the_other_accounts_stay(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    signed_in: str,
    private: list[str],
) -> None:
    bia = new_account(await invite(db, private), email="bia@example.com")
    await web.post("/api/v1/accounts", json=bia)
    await sign_in(other_device, email="bia@example.com")

    assert (await web.post(DELETION, json={"password": PASSWORD})).status_code == 204

    assert (await other_device.get(ME)).json()["email"] == "bia@example.com"


@pytest.mark.parametrize("with_code", [False, True])
async def test_conta_04_3_asks_for_the_code_when_the_authenticator_is_on(
    web: httpx2.AsyncClient, signed_in: str, private: list[str], with_code: bool
) -> None:
    asked = await web.post(f"{ME}/authenticator", json={"password": PASSWORD})
    key = asked.json()["key"]
    private.append(key)
    totp = pyotp.TOTP(key)
    now = datetime.now(UTC)
    # Liga com o código anterior, para o de agora ainda valer
    previous = totp.at(now, counter_offset=-1)
    assert (await web.put(f"{ME}/authenticator", json={"code": previous})).status_code == 204

    code = totp.at(now) if with_code else None
    response = await web.post(DELETION, json={"password": PASSWORD, "code": code})

    assert response.status_code == (204 if with_code else 401)
