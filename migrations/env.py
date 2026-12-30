"""Roda as migrações com o dono das tabelas, em uma transação só."""

import asyncio
from importlib import import_module
from pathlib import Path

from alembic import context
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from src.config import MigrationSettings
from src.models import Base

# Um módulo novo entra na comparação sem ninguém lembrar de importá-lo aqui
for file in sorted(Path("src").glob("*/models.py")):
    import_module(".".join(file.with_suffix("").parts))


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def connect_and_run() -> None:
    url = context.config.attributes.get("url") or str(MigrationSettings().migration_url)
    engine = create_async_engine(url, poolclass=NullPool, hide_parameters=True)
    async with engine.begin() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(connect_and_run())
