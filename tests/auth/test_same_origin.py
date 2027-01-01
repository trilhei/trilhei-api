import httpx2
import pytest
from fastapi import FastAPI

from src.main import create_app
from tests.conftest import APP_URL, make_client, make_settings

LINK_CHECKS = "/api/v1/link-checks"


@pytest.mark.parametrize(
    ("headers", "allowed"),
    [
        ({"Sec-Fetch-Site": "same-origin"}, True),
        ({"Origin": APP_URL}, True),
        ({}, False),
        ({"Sec-Fetch-Site": "cross-site"}, False),
        ({"Sec-Fetch-Site": "same-site"}, False),
        ({"Sec-Fetch-Site": "none"}, False),
        ({"Origin": "https://other.test"}, False),
        ({"Origin": f"{APP_URL}.other.test"}, False),
        ({"Origin": "null"}, False),
        # O navegador é quem diz de onde veio. O Origin só vale quando ele não diz
        ({"Sec-Fetch-Site": "cross-site", "Origin": APP_URL}, False),
    ],
)
async def test_only_the_app_can_write(app: FastAPI, headers: dict[str, str], allowed: bool) -> None:
    async with make_client(app) as client:
        response = await client.post(LINK_CHECKS, json={"token": "invented"}, headers=headers)

    assert response.status_code == (404 if allowed else 403)
    assert response.json()["code"] == ("invalid_link" if allowed else "not_from_app")


async def test_refuses_another_site_before_reading_the_body(app: FastAPI) -> None:
    async with make_client(app) as client:
        response = await client.post(LINK_CHECKS, json={"wrong": True})

    assert response.status_code == 403


@pytest.mark.parametrize("path", ["/link-checks", "/accounts"])
async def test_without_accounts_the_addresses_do_not_exist(path: str) -> None:
    app = create_app(make_settings(accounts_enabled=False))
    async with make_client(app) as client:
        response: httpx2.Response = await client.post(
            f"/api/v1{path}", json={}, headers={"Sec-Fetch-Site": "same-origin"}
        )

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
