import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from src.config import Settings
from src.exceptions import DatabaseUnavailableError


def create_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        str(settings.database_url),
        # Confere a conexão antes de usar, porque o banco dorme e derruba as antigas
        pool_pre_ping=True,
        # A mensagem de erro não leva os valores da consulta
        hide_parameters=True,
        connect_args={"timeout": settings.database_timeout},
    )


async def is_available(engine: AsyncEngine, limit: float) -> bool:
    # Recusa, rede, senha e demora chegam como erros diferentes, e todos dizem o mesmo aqui
    try:
        async with asyncio.timeout(limit), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        return False
    return True


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """Uma sessão por pedido: grava tudo no fim, ou desfaz tudo se algo falhar."""
    settings: Settings = request.app.state.settings
    async with AsyncSession(request.app.state.engine, expire_on_commit=False) as session:
        # Abre a conexão antes da regra, para "banco fora" nunca parecer um erro dela
        try:
            async with asyncio.timeout(settings.database_timeout):
                await session.connection()
        except Exception as error:
            raise DatabaseUnavailableError from error
        yield session
        await session.commit()


# scope="function": o commit termina antes de a resposta sair. No padrão do FastAPI,
# a pessoa receberia 200 mesmo quando o commit falha
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
