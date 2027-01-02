from fastapi import APIRouter, Response

from src.auth.accounts import service
from src.auth.accounts.schemas import AccountDeletion, AccountExport, AccountOut, NewAccount
from src.auth.cookie import clear_session_cookie
from src.auth.credentials import Credentials
from src.auth.dependencies import AppSecret, CurrentSession
from src.database import DbSession

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("", status_code=204)
async def create_account(body: NewAccount, session: DbSession) -> None:
    await service.create_guest(session, body.token, body.email, body.password.get_secret_value())


@router.get("/me")
async def get_my_account(session: DbSession, signed_in: CurrentSession) -> AccountOut:
    account = await service.get_account(session, signed_in.account_id)
    return AccountOut(
        email=account.email, role=account.role, authenticator_on=account.authenticator_on
    )


@router.get("/me/export")
async def export_my_account(session: DbSession, signed_in: CurrentSession) -> AccountExport:
    account = await service.get_account(session, signed_in.account_id)
    return AccountExport(
        email=account.email,
        role=account.role,
        authenticator_on=account.authenticator_on,
        created_at=account.created_at,
        privacy_accepted_at=account.privacy_accepted_at,
        adult_confirmed_at=account.adult_confirmed_at,
    )


# Um POST, porque a senha vai no corpo, e um DELETE com corpo pode perdê-lo no caminho
@router.post("/me/deletion", status_code=204)
async def delete_my_account(
    body: AccountDeletion,
    response: Response,
    session: DbSession,
    secret: AppSecret,
    signed_in: CurrentSession,
) -> None:
    account = await service.get_account(session, signed_in.account_id)
    credentials = Credentials(account.email, body.password, body.code or None)
    await service.delete_account(session, secret, credentials)
    clear_session_cookie(response)
