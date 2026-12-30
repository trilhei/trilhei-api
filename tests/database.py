"""Bancos descartáveis para os testes, no PostgreSQL do Compose."""

import asyncio
from pathlib import Path

from alembic.config import Config
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).parent.parent
SAMPLE_MIGRATIONS = ROOT / "tests" / "migrations"


class TestUrls(BaseSettings):
    __test__ = False
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str
    migration_url: str


def url_for(url: str, database: str) -> str:
    return make_url(url).set(database=database).render_as_string(hide_password=False)


def recreate_database(name: str) -> str:
    """Apaga e cria um banco de teste, e devolve o endereço dele para o dono."""
    if not name.startswith("trilhei_test"):
        raise ValueError(name)
    owner_url = TestUrls().migration_url

    async def run() -> None:
        engine = create_async_engine(owner_url, poolclass=NullPool, isolation_level="AUTOCOMMIT")
        async with engine.connect() as connection:
            await connection.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
            await connection.execute(text(f"CREATE DATABASE {name}"))
        await engine.dispose()

    asyncio.run(run())
    return url_for(owner_url, name)


def alembic_config(url: str, *, with_sample: bool = False) -> Config:
    config = Config(ROOT / "alembic.ini")
    config.attributes["url"] = url
    if with_sample:
        folders = [ROOT / "migrations" / "versions", SAMPLE_MIGRATIONS]
        config.set_main_option("version_locations", ":".join(map(str, folders)))
    return config
