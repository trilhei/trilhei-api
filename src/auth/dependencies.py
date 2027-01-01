"""O que o FastAPI injeta nos endereços da conta."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie

from src.auth.constants import SESSION_COOKIE
from src.auth.sessions.service import SignedIn, find_session
from src.config import Settings
from src.database import DbSession

# auto_error: a resposta de quem não entrou é a nossa, no mesmo formato das outras
session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)
SessionToken = Annotated[str | None, Depends(session_cookie)]


def get_secret(request: Request) -> str:
    settings: Settings = request.app.state.settings
    if settings.app_secret is None:
        raise RuntimeError("APP_SECRET")
    return settings.app_secret.get_secret_value()


AppSecret = Annotated[str, Depends(get_secret)]


async def get_signed_in(session: DbSession, token: SessionToken) -> SignedIn:
    return await find_session(session, token)


CurrentSession = Annotated[SignedIn, Depends(get_signed_in)]
