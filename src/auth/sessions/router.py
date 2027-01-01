from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Response

from src.auth.cookie import clear_session_cookie, set_session_cookie
from src.auth.credentials import Credentials
from src.auth.dependencies import AppSecret, CurrentSession, SessionToken
from src.auth.sessions import service
from src.auth.sessions.schemas import SessionList, SessionOut, SignIn
from src.auth.sessions.service import Browser
from src.database import DbSession

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", status_code=204)
async def sign_in(
    body: SignIn,
    response: Response,
    session: DbSession,
    secret: AppSecret,
    old_token: SessionToken,
    user_agent: Annotated[str, Header(include_in_schema=False)] = "",
) -> None:
    credentials = Credentials(body.email, body.password)
    token = await service.sign_in(session, secret, credentials, Browser(user_agent, old_token))
    set_session_cookie(response, token)


@router.get("")
async def list_sessions(session: DbSession, signed_in: CurrentSession) -> SessionList:
    found = await service.list_sessions(session, signed_in.account_id)
    return SessionList(
        sessions=[
            SessionOut(
                id=item.id,
                browser=item.browser,
                created_at=item.created_at,
                last_used_at=item.last_used_at,
                current=item.id == signed_in.session_id,
            )
            for item in found
        ]
    )


@router.delete("", status_code=204)
async def end_all_sessions(
    response: Response, session: DbSession, signed_in: CurrentSession
) -> None:
    await service.end_all_sessions(session, signed_in.account_id)
    clear_session_cookie(response)


# Antes do endereço com id, que também aceitaria a palavra `current`
@router.delete("/current", status_code=204)
async def sign_out(response: Response, session: DbSession, signed_in: CurrentSession) -> None:
    await service.end_session(session, signed_in.account_id, signed_in.session_id)
    clear_session_cookie(response)


@router.delete("/{session_id}", status_code=204)
async def end_session(session_id: UUID, session: DbSession, signed_in: CurrentSession) -> None:
    await service.end_session(session, signed_in.account_id, session_id)
