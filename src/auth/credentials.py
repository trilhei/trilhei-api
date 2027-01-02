"""Conferir quem a pessoa é. Toda conferência de senha passa por aqui, e conta para a espera."""

from dataclasses import dataclass

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import attempts, passwords
from src.auth.authenticator.codes import find_step
from src.auth.exceptions import WrongCredentialsError
from src.auth.models import Account


@dataclass(frozen=True)
class Credentials:
    email: str
    password: SecretStr
    code: str | None = None


async def check_credentials(
    session: AsyncSession, secret: str, credentials: Credentials
) -> Account:
    """Devolve a conta travada até o fim do pedido, ou recusa sem dizer o que estava errado."""
    # Antes da contagem, que devolve a conexão ao gravar. Depois dela, cada senha na fila
    # seguraria uma conexão, e o servidor inteiro pararia à espera de outra
    found = await session.execute(
        select(Account.id, Account.password_hash).where(Account.email == credentials.email)
    )
    account_id, stored = found.one_or_none() or (None, None)
    email_code = attempts.code_of(secret, credentials.email)
    await attempts.count_attempt(session, email_code)
    if not await passwords.verify_password(credentials.password.get_secret_value(), stored):
        raise WrongCredentialsError
    # A senha pode ter mudado durante a conferência. Travada, a conta não muda até o fim
    account = await session.scalar(
        select(Account)
        .where(Account.id == account_id, Account.password_hash == stored)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if account is None:
        raise WrongCredentialsError
    if account.authenticator_on and not use_code(account, secret, credentials.code):
        raise WrongCredentialsError
    await attempts.forget_attempts(session, email_code)
    return account


def use_code(account: Account, secret: str, code: str | None) -> bool:
    """Confere o código e guarda o intervalo dele, para não valer de novo."""
    if code is None or account.authenticator_key is None:
        return False
    step = find_step(
        secret, account.id, account.authenticator_key, code, account.authenticator_step
    )
    if step is None:
        return False
    account.authenticator_step = step
    return True
