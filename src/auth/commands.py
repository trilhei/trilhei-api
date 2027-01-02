"""Comandos de quem administra: python -m src.auth.commands <comando> [e-mail]

Ficam aqui, e não em `scripts/`, para irem na imagem do servidor.
"""

import argparse
import asyncio
import sys
from collections.abc import Awaitable, Callable

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.accounts.service import create_owner, find_account
from src.auth.authenticator.service import turn_off
from src.auth.constants import MAX_GUESTS
from src.auth.exceptions import AccountExistsError, AccountNotFoundError, GuestLimitError
from src.auth.links.service import NewLink, create_invitation, create_password_link
from src.auth.schemas import Email
from src.config import Settings
from src.database import create_engine


def show(title: str, app_url: str, page: str, link: NewLink) -> str:
    return (
        f"{title}, válido até {link.expires_at:%d/%m/%Y %H:%M} (UTC).\n"
        f"Ele só aparece agora:\n{app_url}/{page}#{link.token}"
    )


async def invite(session: AsyncSession, app_url: str) -> str:
    return show("Convite para uma pessoa", app_url, "invite", await create_invitation(session))


async def add_owner(session: AsyncSession, app_url: str, email: str) -> str:
    link = await create_password_link(session, await create_owner(session, email))
    return show("Conta criada. Link para escolher a senha", app_url, "password", link)


async def reset_password(session: AsyncSession, app_url: str, email: str) -> str:
    link = await create_password_link(session, await find_account(session, email))
    return show("Link para trocar a senha", app_url, "password", link)


async def disable_authenticator(session: AsyncSession, _: str, email: str) -> str:
    await turn_off(session, await find_account(session, email))
    return "Autenticador desligado. Todas as sessões da conta terminaram"


WITHOUT_EMAIL: dict[str, Callable[[AsyncSession, str], Awaitable[str]]] = {
    "create-invitation": invite,
}
WITH_EMAIL: dict[str, Callable[[AsyncSession, str, str], Awaitable[str]]] = {
    "create-owner": add_owner,
    "create-password-link": reset_password,
    "disable-authenticator": disable_authenticator,
}


def clean_email(email: str | None) -> str:
    try:
        return TypeAdapter(Email).validate_python(email)
    except ValidationError:
        sys.exit("E-mail ausente ou em formato inválido")


async def run(name: str, settings: Settings, email: str | None = None) -> str:
    if not settings.accounts_enabled or settings.app_url is None:
        sys.exit("A conta está desligada. Ligue ACCOUNTS_ENABLED")
    engine = create_engine(settings)
    try:
        async with AsyncSession(engine) as session, session.begin():
            if name in WITHOUT_EMAIL:
                return await WITHOUT_EMAIL[name](session, settings.app_url)
            return await WITH_EMAIL[name](session, settings.app_url, clean_email(email))
    except GuestLimitError:
        sys.exit(f"Já há {MAX_GUESTS} vagas ocupadas, entre convidados e convites que ainda valem")
    except AccountExistsError:
        sys.exit("Já existe a conta responsável, ou uma conta com este e-mail")
    except AccountNotFoundError:
        sys.exit("Não há conta com este e-mail")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=[*WITHOUT_EMAIL, *WITH_EMAIL])
    parser.add_argument("email", nargs="?")
    given = parser.parse_args()
    print(asyncio.run(run(given.command, Settings(), given.email)))


if __name__ == "__main__":
    main()
