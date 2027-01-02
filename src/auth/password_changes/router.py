from fastapi import APIRouter

from src.auth.dependencies import AppSecret
from src.auth.password_changes import service
from src.auth.password_changes.schemas import PasswordChange
from src.database import DbSession

router = APIRouter(prefix="/password-changes", tags=["password-changes"])


@router.post("", status_code=204)
async def change_password(body: PasswordChange, session: DbSession, secret: AppSecret) -> None:
    await service.change_password(session, secret, body.token, body.password.get_secret_value())
