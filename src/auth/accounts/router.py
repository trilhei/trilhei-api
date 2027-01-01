from fastapi import APIRouter

from src.auth.accounts import service
from src.auth.accounts.schemas import NewAccount
from src.database import DbSession

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("", status_code=204)
async def create_account(body: NewAccount, session: DbSession) -> None:
    await service.create_guest(session, body.token, body.email, body.password.get_secret_value())
