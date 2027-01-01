"""Todo endereço do contrato pede uma sessão, e nenhum mostra o que é de outra conta."""

import json
from collections.abc import Awaitable, Callable
from uuid import uuid7

import httpx2
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests.auth.conftest import enter, invite, new_account, sign_in
from tests.database import ROOT

PUBLIC = {
    "GET /api/health",
    "POST /api/v1/link-checks",
    "POST /api/v1/accounts",
    "POST /api/v1/password-changes",
    "POST /api/v1/sessions",
}

# O que a sessão da pessoa responsável sem autenticador alcança
LIMITED = {
    "POST /api/v1/accounts/me/authenticator",
    "PUT /api/v1/accounts/me/authenticator",
}


async def session_of(client: httpx2.AsyncClient) -> str:
    found: str = (await client.get("/api/v1/sessions")).json()["sessions"][0]["id"]
    return found


# Como achar, em outra conta, o id que cada endereço recebe. Um endereço novo entra aqui
WITH_ID: dict[str, Callable[[httpx2.AsyncClient], Awaitable[str]]] = {
    "DELETE /api/v1/sessions/{session_id}": session_of,
}


def addresses() -> list[str]:
    paths = json.loads((ROOT / "openapi.json").read_text())["paths"]
    return [f"{method.upper()} {path}" for path, methods in paths.items() for method in methods]


def fill(path: str, value: str) -> str:
    """Troca `{session_id}` por um id."""
    start, _, rest = path.partition("{")
    return start + value + rest.partition("}")[2] if rest else path


def test_the_public_list_only_has_addresses_that_exist() -> None:
    assert set(addresses()) >= PUBLIC | LIMITED | WITH_ID.keys()


@pytest.mark.parametrize("address", [item for item in addresses() if item not in PUBLIC])
async def test_answers_401_without_a_cookie(web: httpx2.AsyncClient, address: str) -> None:
    method, path = address.split()

    response = await web.request(method, fill(path, str(uuid7())), json={})

    assert (response.status_code, response.json()["code"]) == (401, "no_session")


@pytest.mark.parametrize("address", [item for item in addresses() if "{" in item])
async def test_answers_404_to_another_account(
    web: httpx2.AsyncClient,
    other_device: httpx2.AsyncClient,
    db: AsyncSession,
    signed_in: str,
    private: list[str],
    address: str,
) -> None:
    bia = new_account(await invite(db, private), email="bia@example.com")
    await web.post("/api/v1/accounts", json=bia)
    await sign_in(other_device, email="bia@example.com")
    method, path = address.split()
    hers = await WITH_ID[address](other_device)

    response = await web.request(method, fill(path, hers))

    assert response.status_code == 404


@pytest.mark.parametrize("address", [item for item in addresses() if item not in PUBLIC | LIMITED])
async def test_conta_03_10_the_limited_session_answers_403(
    web: httpx2.AsyncClient, owner: str, address: str
) -> None:
    assert (await enter(web, None, owner)).status_code == 204
    method, path = address.split()

    response = await web.request(method, fill(path, str(uuid7())), json={})

    assert (response.status_code, response.json()["code"]) == (403, "authenticator_required")


@pytest.mark.parametrize("address", [item for item in addresses() if not item.startswith("GET ")])
async def test_refuses_to_write_when_the_request_is_not_from_the_app(
    web: httpx2.AsyncClient, address: str
) -> None:
    method, path = address.split()

    response = await web.request(
        method, fill(path, str(uuid7())), json={}, headers={"Sec-Fetch-Site": "cross-site"}
    )

    assert (response.status_code, response.json()["code"]) == (403, "not_from_app")
