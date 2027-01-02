"""O cookie da sessão. `__Host-` faz o navegador recusá-lo fora do https ou vindo de outro site."""

from fastapi import Response

from src.auth.constants import SESSION_COOKIE, SESSION_LIFETIME


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        secure=True,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="strict")
