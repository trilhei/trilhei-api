"""O que o FastAPI injeta nos endereços da conta."""

from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import APIKeyCookie

from src.auth.constants import SESSION_COOKIE
from src.auth.exceptions import AuthenticatorRequiredError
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


UserAgent = Annotated[str, Header(include_in_schema=False)]


async def get_any_session(session: DbSession, token: SessionToken) -> SignedIn:
    return await find_session(session, token)


# Também aceita a sessão limitada. Só os endereços que ligam o autenticador a usam
AnySession = Annotated[SignedIn, Depends(get_any_session)]


def refuse_limited(signed_in: AnySession) -> SignedIn:
    if signed_in.limited:
        raise AuthenticatorRequiredError
    return signed_in


CurrentSession = Annotated[SignedIn, Depends(refuse_limited)]
