from fastapi import APIRouter

from src.auth.accounts import service
from src.auth.accounts.schemas import AccountOut, NewAccount
from src.auth.dependencies import CurrentSession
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
