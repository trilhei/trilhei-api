"""Sessões: abrir, reconhecer, listar e encerrar."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.cleanup import delete_expired
from src.auth.constants import (
    LAST_USE_PRECISION,
    LIMITED_SESSION_LIFETIME,
    SESSION_IDLE_LIMIT,
    SESSION_LIFETIME,
    Role,
)
from src.auth.credentials import Credentials, check_credentials
from src.auth.exceptions import NoSessionError, SessionNotFoundError
from src.auth.models import Session
from src.auth.sessions.browser import browser_name
from src.auth.tokens import create_token, hash_token

MAX_LISTED = 100


@dataclass(frozen=True)
class SignedIn:
    """Quem está fazendo o pedido."""

    session_id: UUID
    account_id: UUID
    limited: bool


@dataclass(frozen=True)
class Browser:
    """De onde a pessoa entra, e o código da sessão que já estava aberta ali."""

    agent: str
    old_token: str | None


def is_open() -> ColumnElement[bool]:
    now = datetime.now(UTC)
    return and_(
        Session.created_at > now - SESSION_LIFETIME,
        Session.last_used_at > now - SESSION_IDLE_LIMIT,
        or_(~Session.limited, Session.created_at > now - LIMITED_SESSION_LIFETIME),
    )


async def sign_in(
    session: AsyncSession, secret: str, credentials: Credentials, browser: Browser
) -> str:
    account = await check_credentials(session, secret, credentials)
    if browser.old_token:
        # Sem isto, a sessão anterior do mesmo navegador ficaria aberta, e sem dono do cookie
        await session.execute(
            delete(Session).where(Session.token_hash == hash_token(browser.old_token))
        )
    await delete_expired(session)
    limited = account.role == Role.OWNER and not account.authenticator_on
    return await open_session(session, account.id, browser.agent, limited=limited)


async def open_session(
    session: AsyncSession, account_id: UUID, agent: str, *, limited: bool = False
) -> str:
    token = create_token()
    now = datetime.now(UTC)
    session.add(
        Session(
            account_id=account_id,
            token_hash=hash_token(token),
            browser=browser_name(agent),
            created_at=now,
            last_used_at=now,
            limited=limited,
        )
    )
    await session.flush()
    return token


async def find_session(session: AsyncSession, token: str | None) -> SignedIn:
    if not token:
        raise NoSessionError
    found = await session.execute(
        select(Session.id, Session.account_id, Session.last_used_at, Session.limited).where(
            Session.token_hash == hash_token(token), is_open()
        )
    )
    row = found.one_or_none()
    if row is None:
        raise NoSessionError
    now = datetime.now(UTC)
    if row.last_used_at <= now - LAST_USE_PRECISION:
        # A condição se repete: de dois pedidos juntos, só um grava
        await session.execute(
            update(Session)
            .where(Session.id == row.id, Session.last_used_at <= now - LAST_USE_PRECISION)
            .values(last_used_at=now)
        )
        # Solta a linha já. Dois pedidos segurando cada um a sua travariam ao encerrar todas
        await session.commit()
    return SignedIn(session_id=row.id, account_id=row.account_id, limited=row.limited)


async def list_sessions(session: AsyncSession, account_id: UUID) -> Sequence[Session]:
    found = await session.scalars(
        select(Session)
        .where(Session.account_id == account_id, is_open())
        .order_by(Session.last_used_at.desc(), Session.id.desc())
        .limit(MAX_LISTED)
    )
    return found.all()


async def end_session(session: AsyncSession, account_id: UUID, session_id: UUID) -> None:
    ended = await session.scalar(
        delete(Session)
        .where(Session.id == session_id, Session.account_id == account_id)
        .returning(Session.id)
    )
    if ended is None:
        raise SessionNotFoundError


async def end_all_sessions(session: AsyncSession, account_id: UUID) -> None:
    await session.execute(delete(Session).where(Session.account_id == account_id))
