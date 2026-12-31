import json
import logging
import sys
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid7

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.exceptions import problem_response

logger = logging.getLogger("trilhei")

PROJECT = Path(__file__).parent.parent


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def describe_error(error: Exception) -> str:
    """Tipo, arquivo e linha. A mensagem fica de fora: a de um erro de banco pode ter dados.

    A linha é a última do nosso código, porque a da biblioteca é a mesma em todo erro de banco.
    """
    frames = traceback.extract_tb(error.__traceback__)
    ours = [frame for frame in frames if is_ours(Path(frame.filename))]
    place = "".join(f" {frame.filename}:{frame.lineno}" for frame in (ours or frames)[-1:])
    return f"{type(error).__name__}{place}"


def is_ours(file: Path) -> bool:
    return file.is_relative_to(PROJECT) and "site-packages" not in file.parts


def route_template(scope: Scope) -> str | None:
    """Endereço da rota sem os valores, como `/api/v1/tasks/{task_id}`.

    A rota de um módulo só conhece a parte dela. O endereço inteiro fica em um dado interno do
    FastAPI, e um teste avisa se uma versão nova mudar esse lugar.
    """
    context = scope.get("fastapi", {}).get("effective_route_context")
    path = getattr(context, "path", None) or getattr(scope.get("route"), "path", None)
    return path if isinstance(path, str) else None


class RequestLog:
    """Camada mais externa: cria o código do pedido, grava uma linha e responde o erro inesperado.

    Se o erro passasse daqui, o servidor gravaria a mensagem inteira no registro.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        request_id = str(uuid7())
        request.state.request_id = request_id
        start = time.perf_counter()
        status: int | None = None
        error_place: str | None = None

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-Id"] = request_id
                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
            error_place = getattr(request.state, "cause", None)
        except Exception as error:
            error_place = describe_error(error)
            if status is None:
                response = problem_response(request, 500, "unexpected_error")
                await response(scope, receive, send_with_headers)
        finally:
            line = {
                "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
                "requestId": request_id,
                "method": scope["method"],
                "route": route_template(scope),
                "status": status,
                "durationMs": round((time.perf_counter() - start) * 1000),
                "error": error_place,
            }
            logger.info(json.dumps(line))
