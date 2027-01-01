from collections.abc import Mapping
from http import HTTPStatus
from typing import ClassVar

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from starlette.exceptions import HTTPException

from src.schemas import FieldProblem, Problem

HTTP_CODES = {
    400: "invalid_request",
    404: "not_found",
    405: "method_not_allowed",
    413: "body_too_large",
}


class ApiError(Exception):
    """Base dos erros de cada módulo. O serviço lança o erro sem conhecer HTTP."""

    status: ClassVar[int]
    code: ClassVar[str]
    title: ClassVar[str]

    def __init__(self, retry_after: int | None = None) -> None:
        """`retry_after`: em quantos segundos vale a pena tentar de novo."""
        super().__init__()
        self.retry_after = retry_after


class DatabaseUnavailableError(ApiError):
    status = 503
    code = "database_unavailable"
    title = "Database unavailable"


def problem_response(
    request: Request,
    status: int,
    code: str,
    title: str | None = None,
    errors: list[FieldProblem] | None = None,
    headers: Mapping[str, str] | None = None,
) -> Response:
    problem = Problem(
        title=title or HTTPStatus(status).phrase,
        status=status,
        code=code,
        request_id=request.state.request_id,
        errors=errors,
    )
    return Response(
        problem.model_dump_json(by_alias=True, exclude_none=True),
        status_code=status,
        headers=headers,
        media_type="application/problem+json",
    )


async def handle_api_error(request: Request, error: ApiError) -> Response:
    # Só o tipo da causa vai para o registro, como senha errada ou banco que não responde
    if error.__cause__:
        request.state.cause = type(error.__cause__).__name__
    headers = None if error.retry_after is None else {"Retry-After": str(error.retry_after)}
    return problem_response(request, error.status, error.code, error.title, headers=headers)


async def handle_http_error(request: Request, error: HTTPException) -> Response:
    # O `detail` fica de fora, porque pode carregar um texto interno
    code = HTTP_CODES.get(error.status_code, "http_error")
    return problem_response(request, error.status_code, code, headers=error.headers)


async def handle_invalid_request(request: Request, error: RequestValidationError) -> Response:
    # Cada item do Pydantic também traz o valor enviado, que não volta na resposta
    errors = [
        FieldProblem(field=".".join(str(part) for part in item["loc"]), code=item["type"])
        for item in error.errors()
    ]
    return problem_response(request, 422, "invalid_request", "Invalid request", errors)


def add_exception_handlers(app: FastAPI) -> None:
    app.exception_handler(ApiError)(handle_api_error)
    app.exception_handler(HTTPException)(handle_http_error)
    app.exception_handler(RequestValidationError)(handle_invalid_request)
