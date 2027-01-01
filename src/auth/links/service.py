"""Links de uso único: criar, conferir e usar."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.constants import (
    INVITATION_LIFETIME,
    MAX_GUESTS,
    MAX_REFUSALS,
    PASSWORD_LINK_LIFETIME,
    LinkKind,
    Role,
)
from src.auth.exceptions import GuestLimitError, InvalidLinkError
from src.auth.models import Account, Link
from src.auth.tokens import create_token, hash_token

# Número qualquer, só nosso: dois comandos com o mesmo esperam um pelo outro
INVITATION_LOCK = 20_261_231


@dataclass(frozen=True)
class NewLink:
    token: str
    expires_at: datetime


def still_works() -> ColumnElement[bool]:
    return and_(
        Link.used_at.is_(None),
        Link.expires_at > datetime.now(UTC),
        Link.refusals < MAX_REFUSALS,
    )


async def create_invitation(session: AsyncSession) -> NewLink:
    await session.execute(select(func.pg_advisory_xact_lock(INVITATION_LOCK)))
    guests = select(func.count()).where(Account.role == Role.GUEST).scalar_subquery()
    invitations = (
        select(func.count())
        .where(Link.kind == LinkKind.INVITATION, still_works())
        .scalar_subquery()
    )
    # As duas contas em uma consulta só: entre uma e outra, um convite poderia virar conta
    if (await session.execute(select(guests + invitations))).scalar_one() >= MAX_GUESTS:
        raise GuestLimitError
    return await create_link(session, LinkKind.INVITATION, INVITATION_LIFETIME)


async def create_password_link(session: AsyncSession, account_id: UUID) -> NewLink:
    """Cria o link, e o anterior da mesma conta deixa de valer."""
    await session.execute(delete(Link).where(Link.account_id == account_id))
    return await create_link(session, LinkKind.PASSWORD, PASSWORD_LINK_LIFETIME, account_id)


async def create_link(
    session: AsyncSession, kind: LinkKind, lifetime: timedelta, account_id: UUID | None = None
) -> NewLink:
    token = create_token()
    expires_at = datetime.now(UTC) + lifetime
    session.add(
        Link(kind=kind, token_hash=hash_token(token), expires_at=expires_at, account_id=account_id)
    )
    await session.flush()
    return NewLink(token, expires_at)


async def find_link(session: AsyncSession, token: str, kind: LinkKind | None = None) -> Link:
    """Acha um link que ainda vale, sem usá-lo."""
    search = select(Link).where(Link.token_hash == hash_token(token), still_works())
    link = await session.scalar(search if kind is None else search.where(Link.kind == kind))
    if link is None:
        raise InvalidLinkError
    return link


async def use_link(session: AsyncSession, token: str, kind: LinkKind) -> UUID:
    """Marca o uso em uma instrução só. De dois pedidos juntos, o segundo espera e não acha nada."""
    link_id: UUID | None = await session.scalar(
        update(Link)
        .where(Link.token_hash == hash_token(token), Link.kind == kind, still_works())
        .values(used_at=datetime.now(UTC))
        .returning(Link.id)
    )
    if link_id is None:
        raise InvalidLinkError
    return link_id


async def refuse_use(session: AsyncSession, link_id: UUID) -> None:
    """Devolve o link e conta a recusa."""
    await session.execute(
        update(Link).where(Link.id == link_id).values(used_at=None, refusals=Link.refusals + 1)
    )
