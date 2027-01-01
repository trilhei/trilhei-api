"""Apaga o que venceu."""

from datetime import UTC, datetime

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.constants import (
    ATTEMPTS_LIFETIME,
    LIMITED_SESSION_LIFETIME,
    SESSION_IDLE_LIMIT,
    SESSION_LIFETIME,
)
from src.auth.models import Link, LoginAttempt, Session


async def delete_expired(session: AsyncSession) -> None:
    """Pula a linha que outro pedido está usando, para dois deles não esperarem um pelo outro."""
    now = datetime.now(UTC)
    links = select(Link.id).where(Link.expires_at <= now)
    attempts = select(LoginAttempt.email_code).where(
        LoginAttempt.updated_at <= now - ATTEMPTS_LIFETIME
    )
    sessions = select(Session.id).where(
        or_(
            Session.created_at <= now - SESSION_LIFETIME,
            Session.last_used_at <= now - SESSION_IDLE_LIMIT,
            and_(Session.limited, Session.created_at <= now - LIMITED_SESSION_LIFETIME),
        )
    )
    for statement in (
        delete(Link).where(Link.id.in_(links.with_for_update(skip_locked=True))),
        delete(LoginAttempt).where(
            LoginAttempt.email_code.in_(attempts.with_for_update(skip_locked=True))
        ),
        delete(Session).where(Session.id.in_(sessions.with_for_update(skip_locked=True))),
    ):
        await session.execute(statement)
