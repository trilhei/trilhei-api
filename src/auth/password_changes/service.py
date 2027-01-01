"""Trocar a senha com um link."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import attempts, passwords
from src.auth.constants import LinkKind
from src.auth.exceptions import InvalidLinkError
from src.auth.links import service as links
from src.auth.models import Account
from src.auth.sessions.service import end_all_sessions


async def change_password(session: AsyncSession, secret: str, token: str, password: str) -> None:
    """Quem pediu o link pode ter perdido o controle da conta, então todas as sessões terminam."""
    link = await links.find_link(session, token, LinkKind.PASSWORD)
    email = await session.scalar(select(Account.email).where(Account.id == link.account_id))
    if email is None:
        raise InvalidLinkError
    password_hash = await passwords.protect(password, email)
    # A conta é travada antes do link, a mesma ordem da exclusão, para um não esperar o outro
    account = await session.scalar(
        select(Account).where(Account.id == link.account_id).with_for_update()
    )
    await links.use_link(session, token, LinkKind.PASSWORD)
    if account is None:
        raise InvalidLinkError
    account.password_hash = password_hash
    await end_all_sessions(session, account.id)
    await attempts.forget_attempts(session, attempts.code_of(secret, email))
