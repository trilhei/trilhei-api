from enum import StrEnum
from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import AfterValidator, Field, PostgresDsn, SecretStr, UrlConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Só o driver assíncrono serve. Outro endereço falharia no primeiro pedido, e não ao iniciar
DatabaseUrl = Annotated[PostgresDsn, UrlConstraints(allowed_schemes=["postgresql+asyncpg"])]

# O mesmo do .env.example, que qualquer pessoa pode ler
EXAMPLE_SECRET = "local-only-secret-that-hosting-refuses"  # noqa: S105


def only_origin(url: str) -> str:
    """O navegador envia o `Origin` sem caminho, e os dois precisam ser iguais."""
    parts = urlsplit(url.removesuffix("/").lower())
    origin = f"{parts.scheme}://{parts.netloc}"
    if parts.scheme not in {"http", "https"} or not parts.hostname or "@" in parts.netloc:
        raise ValueError("use an address like https://example.com")
    if parts.geturl() != origin:
        raise ValueError("use only the address, without a path")
    return origin


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    PREVIEW = "preview"
    PRODUCTION = "production"


class Settings(BaseSettings):
    # hide_input_in_errors: a mensagem diz o nome do campo, sem o valor.
    # env_ignore_empty: o Compose envia vazio o que falta no .env
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True, env_ignore_empty=True
    )

    environment: Environment
    database_url: DatabaseUrl
    # O SQLAlchemy gasta até mais 2 segundos para fechar uma conexão muda: 10 no total
    database_timeout: float = 8

    # Desligada, os endereços da conta não existem
    accounts_enabled: bool = False
    app_url: Annotated[str, AfterValidator(only_origin)] | None = None
    app_secret: Annotated[SecretStr, Field(min_length=32)] | None = None

    @model_validator(mode="after")
    def check_accounts(self) -> Self:
        if not self.accounts_enabled:
            return self
        if self.app_url is None:
            raise ValueError("APP_URL is required when ACCOUNTS_ENABLED is on")
        if self.app_secret is None:
            raise ValueError("APP_SECRET is required when ACCOUNTS_ENABLED is on")
        if self.environment in {Environment.PREVIEW, Environment.PRODUCTION}:
            if self.app_secret.get_secret_value() == EXAMPLE_SECRET:
                raise ValueError("APP_SECRET is the one from .env.example")
            if not self.app_url.startswith("https://"):
                raise ValueError("APP_URL needs https")
        return self


class MigrationSettings(BaseSettings):
    """Endereço do dono das tabelas. Fica fora de `Settings` porque a API não o recebe."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    migration_url: DatabaseUrl
