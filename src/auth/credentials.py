"""Conferir quem a pessoa é. Toda conferência de senha passa por aqui, e conta para a espera."""

from dataclasses import dataclass

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import attempts, passwords
from src.auth.exceptions import WrongCredentialsError
from src.auth.models import Account


@dataclass(frozen=True)
class Credentials:
    email: str
    password: SecretStr


async def check_credentials(
    session: AsyncSession, secret: str, credentials: Credentials
) -> Account:
    """Devolve a conta travada até o fim do pedido, ou recusa sem dizer o que estava errado."""
    email_code = attempts.code_of(secret, credentials.email)
    await attempts.count_attempt(session, email_code)
    found = await session.execute(
        select(Account.id, Account.password_hash).where(Account.email == credentials.email)
    )
    account_id, stored = found.one_or_none() or (None, None)
    if not await passwords.verify_password(credentials.password.get_secret_value(), stored):
        raise WrongCredentialsError
    # A senha pode ter mudado durante a conferência. Travada, a conta não muda até o fim
    account = await session.scalar(
        select(Account)
        .where(Account.id == account_id, Account.password_hash == stored)
        .with_for_update()
    )
    if account is None:
        raise WrongCredentialsError
    await attempts.forget_attempts(session, email_code)
    return account
