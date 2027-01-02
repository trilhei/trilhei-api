"""As tabelas da conta. Ficam juntas, porque a migração as procura em `src/*/models.py`."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid7

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Enum, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from src.auth.constants import LinkKind, Role
from src.models import Base


def values_of(kind: type[StrEnum]) -> list[str]:
    """O banco guarda `guest`, igual ao contrato. No padrão, ele guardaria `GUEST`."""
    return [item.value for item in kind]


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        Index(
            "accounts_one_owner_idx", "role", unique=True, postgresql_where=text("role = 'owner'")
        ),
        # A conta responsável nasce por comando, antes de escolher a senha
        CheckConstraint(
            "role = 'owner' OR (password_hash IS NOT NULL"
            " AND privacy_accepted_at IS NOT NULL AND adult_confirmed_at IS NOT NULL)",
            name="guest_complete",
        ),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        CheckConstraint(
            "authenticator_step IS NULL OR authenticator_key IS NOT NULL",
            name="authenticator_has_key",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    role: Mapped[Role] = mapped_column(Enum(Role, name="role", values_callable=values_of))
    password_hash: Mapped[str | None]
    privacy_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    adult_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Cifrada com APP_SECRET
    authenticator_key: Mapped[bytes | None]
    # O intervalo do último código aceito. Vazio, o autenticador ainda não foi ligado
    authenticator_step: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )

    @property
    def authenticator_on(self) -> bool:
        return self.authenticator_step is not None


class Link(Base):
    """Endereço de uso único. O código inteiro só existe no link que a pessoa recebe."""

    __tablename__ = "links"
    __table_args__ = (
        CheckConstraint(
            "(kind = 'password') = (account_id IS NOT NULL)", name="only_password_has_account"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    kind: Mapped[LinkKind] = mapped_column(
        Enum(LinkKind, name="link_kind", values_callable=values_of)
    )
    # De quem é a senha que o link troca. Um convite ainda não tem conta
    account_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refusals: Mapped[int] = mapped_column(server_default=text("0"))


class Session(Base):
    """Um navegador em que a pessoa entrou. O código do cookie só existe no cookie."""

    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    browser: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Só serve para ligar o autenticador
    limited: Mapped[bool] = mapped_column(server_default=text("false"))


class LoginAttempt(Base):
    """Erros seguidos de um e-mail, com ou sem conta. O e-mail em si não é guardado."""

    __tablename__ = "login_attempts"

    email_code: Mapped[str] = mapped_column(String(64), primary_key=True)
    failures: Mapped[int]
    wait_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
