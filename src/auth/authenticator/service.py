"""Ligar e desligar o autenticador."""

from dataclasses import dataclass
from uuid import UUID

import pyotp
from pydantic import SecretStr
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import attempts
from src.auth.accounts.service import get_account
from src.auth.authenticator.codes import encrypt_key, find_step
from src.auth.constants import AUTHENTICATOR_ISSUER
from src.auth.credentials import Credentials, check_credentials
from src.auth.exceptions import (
    AuthenticatorAlreadyOnError,
    AuthenticatorWithoutKeyError,
    NoSessionError,
    WrongCredentialsError,
)
from src.auth.models import Account, Session
from src.auth.sessions.service import SignedIn, end_all_sessions, open_session


@dataclass(frozen=True)
class NewKey:
    key: str
    uri: str


async def create_key(
    session: AsyncSession, secret: str, account_id: UUID, password: SecretStr
) -> NewKey:
    """Cria a chave, ainda desligada. Uma chave anterior que não foi ligada deixa de valer."""
    account = await get_account(session, account_id)
    if account.authenticator_on:
        raise AuthenticatorAlreadyOnError
    account = await check_credentials(session, secret, Credentials(account.email, password))
    key = pyotp.random_base32()
    account.authenticator_key = encrypt_key(secret, account.id, key)
    uri = pyotp.TOTP(key).provisioning_uri(name=account.email, issuer_name=AUTHENTICATOR_ISSUER)
    return NewKey(key, uri)


async def turn_on(
    session: AsyncSession, secret: str, signed_in: SignedIn, code: str, agent: str
) -> str | None:
    """Liga com um código certo. Devolve o código da sessão nova, se a atual era limitada."""
    account = await get_account(session, signed_in.account_id)
    # Antes da contagem, para um pedido sem sentido não gastar uma tentativa
    read_key(account)
    email_code = attempts.code_of(secret, account.email)
    await attempts.count_attempt(session, email_code)
    account = await lock_account(session, signed_in.account_id)
    # A senha pode ter mudado depois do começo do pedido, e isso encerra as sessões. Sem conferir
    # de novo, quem perdeu o acesso ligaria o autenticador com a própria chave e ficaria na conta
    if await session.get(Session, signed_in.session_id) is None:
        raise NoSessionError
    step = find_step(secret, account.id, read_key(account), code, None)
    if step is None:
        raise WrongCredentialsError
    account.authenticator_step = step
    await attempts.forget_attempts(session, email_code)
    if not signed_in.limited:
        return None
    await session.execute(
        delete(Session).where(Session.account_id == account.id, Session.limited.is_(True))
    )
    return await open_session(session, account.id, agent)


def read_key(account: Account) -> bytes:
    """A chave que espera ser ligada."""
    if account.authenticator_on:
        raise AuthenticatorAlreadyOnError
    if account.authenticator_key is None:
        raise AuthenticatorWithoutKeyError
    return account.authenticator_key


async def lock_account(session: AsyncSession, account_id: UUID) -> Account:
    """A conta como está agora, travada: a chave pode ter mudado depois da primeira leitura."""
    account = await session.scalar(
        select(Account)
        .where(Account.id == account_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if account is None:
        raise NoSessionError
    return account


async def turn_off(session: AsyncSession, account_id: UUID) -> None:
    """Para quem perdeu o celular. Só um comando chega aqui."""
    account = await lock_account(session, account_id)
    account.authenticator_key = None
    account.authenticator_step = None
    await end_all_sessions(session, account_id)
