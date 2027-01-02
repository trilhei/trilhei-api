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

# Uma senha sorteada e esquecida. Conferi-la custa o mesmo que conferir a de uma conta
FAKE_HASH = (
    "$argon2id$v=19$m=19456,t=2,p=1$vEpv+hodhf8zw9sSeiUgAg"
    "$MtWhGcktVz7U4nX2hHI/IMg+Wn34Qx5/rA6SVspqbwo"
)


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


async def verify_password(password: str, stored: str | None) -> bool:
    """Sem um hash guardado, confere a senha falsa, para a demora não mostrar a diferença."""
    right = await asyncio.get_running_loop().run_in_executor(
        POOL, HASHER.verify, normalize(password), stored or FAKE_HASH
    )
    return right and stored is not None
