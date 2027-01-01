"""Comandos de quem administra: python -m src.auth.commands <comando>

Ficam aqui, e não em `scripts/`, para irem na imagem do servidor.
"""

import argparse
import asyncio
import sys
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.constants import MAX_GUESTS
from src.auth.exceptions import GuestLimitError
from src.auth.links.service import create_invitation
from src.config import Settings
from src.database import create_engine


async def invite(session: AsyncSession, app_url: str) -> str:
    try:
        link = await create_invitation(session)
    except GuestLimitError:
        sys.exit(f"Já há {MAX_GUESTS} vagas ocupadas, entre convidados e convites que ainda valem")
    return (
        f"Convite para uma pessoa, válido até {link.expires_at:%d/%m/%Y %H:%M} (UTC).\n"
        f"Ele só aparece agora:\n{app_url}/invite#{link.token}"
    )


COMMANDS: dict[str, Callable[[AsyncSession, str], Awaitable[str]]] = {
    "create-invitation": invite,
}


async def run(name: str, settings: Settings) -> str:
    if not settings.accounts_enabled or settings.app_url is None:
        sys.exit("A conta está desligada. Ligue ACCOUNTS_ENABLED")
    engine = create_engine(settings)
    try:
        async with AsyncSession(engine) as session, session.begin():
            return await COMMANDS[name](session, settings.app_url)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=COMMANDS)
    print(asyncio.run(run(parser.parse_args().command, Settings())))


if __name__ == "__main__":
    main()
