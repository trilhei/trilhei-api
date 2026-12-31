from enum import StrEnum
from typing import Annotated

from pydantic import PostgresDsn, UrlConstraints
from pydantic_settings import BaseSettings, SettingsConfigDict

# Só o driver assíncrono serve. Outro endereço falharia no primeiro pedido, e não ao iniciar
DatabaseUrl = Annotated[PostgresDsn, UrlConstraints(allowed_schemes=["postgresql+asyncpg"])]


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    PREVIEW = "preview"
    PRODUCTION = "production"


class Settings(BaseSettings):
    # hide_input_in_errors: a mensagem diz o nome do campo, sem o valor
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    environment: Environment
    database_url: DatabaseUrl
    # O SQLAlchemy gasta até mais 2 segundos para fechar uma conexão muda: 10 no total
    database_timeout: float = 8


class MigrationSettings(BaseSettings):
    """Endereço do dono das tabelas. Fica fora de `Settings` porque a API não o recebe."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    migration_url: DatabaseUrl
