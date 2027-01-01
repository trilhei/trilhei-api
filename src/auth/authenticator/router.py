from fastapi import APIRouter, Response

from src.auth.authenticator import service
from src.auth.authenticator.schemas import KeyOut, NewKey, TurnOn
from src.auth.cookie import set_session_cookie
from src.auth.dependencies import AnySession, AppSecret, UserAgent
from src.database import DbSession

router = APIRouter(prefix="/accounts/me/authenticator", tags=["authenticator"])


@router.post("")
async def create_key(
    body: NewKey, session: DbSession, secret: AppSecret, signed_in: AnySession
) -> KeyOut:
    created = await service.create_key(session, secret, signed_in.account_id, body.password)
    return KeyOut(key=created.key, uri=created.uri)


@router.put("", status_code=204)
async def turn_on(
    body: TurnOn,
    response: Response,
    session: DbSession,
    secret: AppSecret,
    signed_in: AnySession,
    user_agent: UserAgent = "",
) -> None:
    token = await service.turn_on(session, secret, signed_in, body.code, user_agent)
    if token is not None:
        set_session_cookie(response, token)
