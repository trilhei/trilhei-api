import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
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
        # Uma conta devolve a conexão no meio do pedido, e a próxima espera o mesmo tempo
        pool_timeout=settings.database_timeout,
        # Um limite para conectar e outro para cada consulta
        connect_args={
            "timeout": settings.database_timeout,
            "command_timeout": settings.database_timeout,
        },
    )


async def check_database(engine: AsyncEngine, limit: float) -> None:
    # Recusa, rede, senha e demora chegam como erros diferentes, e a resposta é a mesma
    try:
        async with asyncio.timeout(limit), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as error:
        raise DatabaseUnavailableError from error


def is_lost(error: Exception) -> bool:
    """O banco parou de responder, a conexão caiu ou nenhuma ficou livre a tempo."""
    return isinstance(error, (TimeoutError, PoolTimeoutError)) or (
        isinstance(error, DBAPIError) and error.connection_invalidated
    )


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
        try:
            yield session
            await session.commit()
        except Exception as error:
            if not is_lost(error):
                raise
            await session.invalidate()
            raise DatabaseUnavailableError from error


# scope="function": o commit termina antes de a resposta sair. No padrão do FastAPI,
# a pessoa receberia 200 mesmo quando o commit falha
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
