import asyncio
import threading
from unittest.mock import patch

import pytest

from src.auth import passwords


@pytest.mark.parametrize("action", ["hash", "verify"])
async def test_at_most_four_passwords_are_calculated_at_once(action: str) -> None:
    """Cada conta usa 19 MiB. Sem limite, muitos pedidos juntos derrubariam o servidor."""
    lock = threading.Lock()
    running = highest = 0
    pause = threading.Event()

    def slow(*_: str) -> str:
        nonlocal running, highest
        with lock:
            running += 1
            highest = max(highest, running)
        pause.wait(0.02)
        with lock:
            running -= 1
        return "hash"

    async def calculate() -> None:
        if action == "hash":
            await passwords.hash_password("x")
        else:
            await passwords.verify_password("x", "hash")

    with patch.object(passwords.HASHER, action, slow):
        await asyncio.gather(*(calculate() for _ in range(12)))

    assert highest == 4


async def test_the_same_accent_typed_in_two_ways_is_the_same_password() -> None:
    """Um aparelho pode enviar `é` como um caractere, e outro como `e` mais o acento."""
    stored = await passwords.hash_password("caf\u00e9 na trilha cedo")

    assert passwords.HASHER.verify(passwords.normalize("cafe\u0301 na trilha cedo"), stored)
