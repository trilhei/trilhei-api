"""Espera depois de erros seguidos, contada por e-mail."""

import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.constants import FIRST_WAIT, FREE_ATTEMPTS, LONGEST_WAIT
from src.auth.exceptions import TooManyAttemptsError
from src.auth.models import LoginAttempt
from src.auth.secret import derive


def code_of(secret: str, email: str) -> str:
    """Com a tabela na mão, sem o segredo, ninguém descobre de quem é a linha."""
    return derive(secret, "login-attempt", email).hex()


async def count_attempt(session: AsyncSession, email_code: str) -> None:
    """Conta antes de conferir a senha, e grava na hora.

    Uma instrução só soma e diz se há espera. Se a conta viesse depois, vários pedidos juntos
    passariam do limite. Se ela não fosse gravada aqui, o erro da senha a desfaria.
    """
    now = datetime.now(UTC)
    failures = LoginAttempt.failures + 1
    doubled = FIRST_WAIT * func.power(2, func.least(failures - FREE_ATTEMPTS, 10))
    wait_until = case((failures >= FREE_ATTEMPTS, now + func.least(doubled, LONGEST_WAIT)))
    counted = await session.scalar(
        insert(LoginAttempt)
        .values(email_code=email_code, failures=1, updated_at=now)
        .on_conflict_do_update(
            index_elements=[LoginAttempt.email_code],
            set_={"failures": failures, "wait_until": wait_until, "updated_at": now},
            where=or_(LoginAttempt.wait_until.is_(None), LoginAttempt.wait_until <= now),
        )
        .returning(LoginAttempt.failures)
    )
    await session.commit()
    if counted is None:
        raise TooManyAttemptsError(await seconds_left(session, email_code, now))


async def seconds_left(session: AsyncSession, email_code: str, now: datetime) -> int:
    wait_until = await session.scalar(
        select(LoginAttempt.wait_until).where(LoginAttempt.email_code == email_code)
    )
    # A espera pode ter acabado entre as duas consultas
    left = wait_until - now if wait_until else timedelta(0)
    return max(1, math.ceil(left.total_seconds()))


async def forget_attempts(session: AsyncSession, email_code: str) -> None:
    await session.execute(delete(LoginAttempt).where(LoginAttempt.email_code == email_code))
