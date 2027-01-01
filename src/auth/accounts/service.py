"""Criar e achar contas."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import passwords
from src.auth.constants import LinkKind, Role
from src.auth.credentials import Credentials, check_credentials
from src.auth.exceptions import (
    AccountExistsError,
    AccountNotFoundError,
    EmailTakenError,
    NoSessionError,
)
from src.auth.links import service as links
from src.auth.models import Account


async def create_guest(session: AsyncSession, token: str, email: str, password: str) -> None:
    # Antes da conta pesada, para um código inventado não ocupar o servidor
    await links.find_link(session, token, LinkKind.INVITATION)
    password_hash = await passwords.protect(password, email)
    link_id = await links.use_link(session, token, LinkKind.INVITATION)
    now = datetime.now(UTC)
    created = await session.scalar(
        insert(Account)
        .values(
            email=email,
            role=Role.GUEST,
            password_hash=password_hash,
            privacy_accepted_at=now,
            adult_confirmed_at=now,
        )
        .on_conflict_do_nothing(index_elements=[Account.email])
        .returning(Account.id)
    )
    if created is None:
        await links.refuse_use(session, link_id)
        # Grava antes do erro, que desfaria a contagem e deixaria tentar sem limite
        await session.commit()
        raise EmailTakenError


async def create_owner(session: AsyncSession, email: str) -> UUID:
    """Cria a conta responsável, ainda sem senha. Ela é escolhida por um link."""
    # Sem dizer a regra, o conflito vale para as duas: e-mail repetido e segunda conta responsável
    created: UUID | None = await session.scalar(
        insert(Account)
        .values(email=email, role=Role.OWNER)
        .on_conflict_do_nothing()
        .returning(Account.id)
    )
    if created is None:
        raise AccountExistsError
    return created


async def find_account(session: AsyncSession, email: str) -> UUID:
    """A conta que um comando vai mudar, travada na mesma ordem dos pedidos: conta e depois link."""
    found = await session.scalar(select(Account.id).where(Account.email == email).with_for_update())
    if found is None:
        raise AccountNotFoundError
    return found


async def get_account(session: AsyncSession, account_id: UUID) -> Account:
    """A conta de quem está na sessão. Sem ela, a conta foi excluída no meio do pedido."""
    account = await session.scalar(select(Account).where(Account.id == account_id))
    if account is None:
        raise NoSessionError
    return account


async def delete_account(session: AsyncSession, secret: str, credentials: Credentials) -> None:
    """Exclui na hora. O banco apaga junto as sessões e os links da conta."""
    account = await check_credentials(session, secret, credentials)
    await session.execute(delete(Account).where(Account.id == account.id))
