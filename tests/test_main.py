import json
from collections.abc import AsyncIterator
from datetime import date, datetime
from uuid import UUID

import httpx2
import pytest
from fastapi import APIRouter, FastAPI

from src.config import Environment
from src.main import create_app
from src.schemas import ApiModel
from tests.conftest import make_settings


class TaskIn(ApiModel):
    title: str
    due_date: date


sample = APIRouter(prefix="/tasks")


@sample.get("/fail")
async def fail() -> None:
    raise RuntimeError("secret text of a task")


@sample.put("/{task_id}")
async def save_task(task_id: UUID, data: TaskIn) -> TaskIn:
    return data


@pytest.fixture
def app() -> FastAPI:
    app = create_app(make_settings())
    # Como um módulo de verdade: um router dentro do outro, cada um com a sua parte do endereço
    version = APIRouter(prefix="/api/v1")
    version.include_router(sample)
    app.include_router(version)
    return app


TASK_ID = "0198f0a0-0000-7000-8000-000000000001"


async def test_api_02_5_same_code_in_answer_and_log(
    client: httpx2.AsyncClient, log: pytest.LogCaptureFixture
) -> None:
    response = await client.get("/nothing", headers={"X-Request-Id": "sent-by-caller"})

    line = json.loads(log.messages[-1])
    assert UUID(response.headers["X-Request-Id"])
    assert line["requestId"] == response.headers["X-Request-Id"] == response.json()["requestId"]


async def test_api_02_6_unexpected_error_hides_detail(
    client: httpx2.AsyncClient,
    log: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    response = await client.get("/api/v1/tasks/fail")

    assert response.status_code == 500
    assert response.headers["Content-Type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "code": "unexpected_error",
        "requestId": response.headers["X-Request-Id"],
    }
    output = capfd.readouterr()
    assert "secret text" not in log.text + output.out + output.err
    error = json.loads(log.messages[-1])["error"]
    assert error.startswith("RuntimeError ")
    assert "tests/test_main.py:" in error


async def test_log_has_one_line_without_personal_data(
    client: httpx2.AsyncClient, log: pytest.LogCaptureFixture
) -> None:
    await client.put(
        f"/api/v1/tasks/{TASK_ID}?note=query-text",
        json={"title": "title-text", "dueDate": "2027-01-01"},
        headers={"Cookie": "session=cookie-text", "Authorization": "Bearer access-text"},
    )

    lines = [record.getMessage() for record in log.records if record.name == "trilhei"]
    assert len(lines) == 1
    line = json.loads(lines[0])
    assert list(line) == ["time", "requestId", "method", "route", "status", "durationMs", "error"]
    assert datetime.fromisoformat(line["time"]).utcoffset() is not None
    assert (line["method"], line["route"]) == ("PUT", "/api/v1/tasks/{task_id}")
    assert (line["status"], line["error"]) == (200, None)
    for private in ("title-text", "query-text", "cookie-text", "access-text", TASK_ID, "127.0.0.1"):
        assert private not in lines[0]


async def test_log_does_not_keep_an_unknown_address(
    client: httpx2.AsyncClient, log: pytest.LogCaptureFixture
) -> None:
    response = await client.get("/typed-by-someone")

    assert (response.status_code, response.json()["code"]) == (404, "not_found")
    assert "typed-by-someone" not in log.messages[-1]
    assert json.loads(log.messages[-1])["route"] is None


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
async def test_api_02_7_docs_are_closed_in_production(path: str) -> None:
    status = {}
    for environment in (Environment.LOCAL, Environment.PRODUCTION):
        transport = httpx2.ASGITransport(create_app(make_settings(environment)))
        async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
            status[environment] = (await client.get(path)).status_code

    assert status == {Environment.LOCAL: 200, Environment.PRODUCTION: 404}


async def test_wrong_method_follows_the_error_format(client: httpx2.AsyncClient) -> None:
    response = await client.delete(f"/api/v1/tasks/{TASK_ID}")

    assert (response.status_code, response.json()["code"]) == (405, "method_not_allowed")
    assert response.headers["Allow"] == "PUT"


@pytest.mark.parametrize("known_size", [True, False])
async def test_refuses_a_body_over_1_mb(client: httpx2.AsyncClient, known_size: bool) -> None:
    body = b'{"title": "' + b"a" * 1024 * 1024 + b'"}'

    async def chunks() -> AsyncIterator[bytes]:
        yield body[:1000]
        yield body[1000:]

    response = await client.put(
        f"/api/v1/tasks/{TASK_ID}",
        content=body if known_size else chunks(),
        headers={"Content-Type": "application/json"},
    )

    assert (response.status_code, response.json()["code"]) == (413, "body_too_large")
    assert response.json()["requestId"] == response.headers["X-Request-Id"]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"title": "a", "dueDate": "wrong-value"}, "body.dueDate"),
        ({"title": "a", "dueDate": "2027-01-01", "color": "wrong-value"}, "body.color"),
        ({"title": "wrong-value"}, "body.dueDate"),
    ],
)
async def test_invalid_field_is_named_without_the_value(
    client: httpx2.AsyncClient, body: dict[str, str], field: str
) -> None:
    response = await client.put(f"/api/v1/tasks/{TASK_ID}", json=body)

    assert (response.status_code, response.json()["code"]) == (422, "invalid_request")
    assert [error["field"] for error in response.json()["errors"]] == [field]
    assert "wrong-value" not in response.text


async def test_a_body_that_is_not_text_follows_the_error_format(
    client: httpx2.AsyncClient,
) -> None:
    response = await client.put(
        f"/api/v1/tasks/{TASK_ID}",
        content=b'{"title": "\xff"}',
        headers={"Content-Type": "application/json"},
    )

    assert (response.status_code, response.json()["code"]) == (400, "invalid_request")


@pytest.mark.parametrize("path", ["/nothing", "/api/v1/tasks/fail", "/openapi.json"])
async def test_headers_in_every_answer(client: httpx2.AsyncClient, path: str) -> None:
    headers = (await client.get(path)).headers

    assert headers["Cache-Control"] == "no-store"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "Server" not in headers
