"""Regra e proteção da senha."""

import asyncio
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from src.auth.exceptions import PasswordIsEmailError

MIN_LENGTH = 15
MAX_LENGTH = 128
MIN_DIFFERENT = 5

# O mínimo da OWASP para o Argon2id: 19 MiB e 2 voltas
HASHER = PasswordHash((Argon2Hasher(time_cost=2, memory_cost=19 * 1024, parallelism=1),))
# A conta é pesada e travaria os outros pedidos. No máximo quatro por vez, para segurar a memória
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="password")


def normalize(password: str) -> str:
    """O mesmo acento pode chegar como um caractere ou como dois, conforme o aparelho."""
    return unicodedata.normalize("NFKC", password)


def is_repeated(password: str) -> bool:
    return len(set(password)) < MIN_DIFFERENT


async def protect(password: str, email: str) -> str:
    """Confere o que depende da conta e devolve o hash."""
    if password.strip().lower() == email:
        raise PasswordIsEmailError
    return await hash_password(password)


async def hash_password(password: str) -> str:
    return await asyncio.get_running_loop().run_in_executor(POOL, HASHER.hash, normalize(password))
