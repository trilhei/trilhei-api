"""Criar a conta."""

from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import passwords
from src.auth.constants import LinkKind, Role
from src.auth.exceptions import EmailTakenError
from src.auth.links import service as links
from src.auth.models import Account


async def create_guest(session: AsyncSession, token: str, email: str, password: str) -> None:
    # Antes da conta pesada, para um código inventado não ocupar o servidor
    await links.check_link(session, token)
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
