from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.exceptions import problem_response


class BodyLimit:
    """Recusa com 413 o corpo acima do limite.

    O limite do próprio FastAPI responde em texto puro, sem o código do erro e o do pedido.
    """

    def __init__(self, app: ASGIApp, max_size: int) -> None:
        self.app = app
        self.max_size = max_size

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = Headers(scope=scope).get("Content-Length", "")
        if declared.isdecimal() and int(declared) > self.max_size:
            response = problem_response(Request(scope), 413, "body_too_large")
            await response(scope, receive, send)
            return

        # Quem envia aos pedaços não declara o tamanho, então ele é somado na chegada
        size = 0

        async def receive_with_limit() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > self.max_size:
                raise HTTPException(413)
            return message

        await self.app(scope, receive_with_limit, send)
