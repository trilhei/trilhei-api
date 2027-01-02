"""Chave e códigos do autenticador."""

import hmac
import os
import time
from uuid import UUID

import pyotp
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from src.auth.secret import derive

STEP_SECONDS = 30
NONCE_BYTES = 12


def cipher(secret: str) -> AESGCM:
    return AESGCM(derive(secret, "authenticator-key"))


def encrypt_key(secret: str, account_id: UUID, key: str) -> bytes:
    """O id da conta entra na cifra, para a chave de uma não servir em outra."""
    nonce = os.urandom(NONCE_BYTES)
    return nonce + cipher(secret).encrypt(nonce, key.encode(), account_id.bytes)


def decrypt_key(secret: str, account_id: UUID, stored: bytes) -> str | None:
    nonce, encrypted = stored[:NONCE_BYTES], stored[NONCE_BYTES:]
    try:
        return cipher(secret).decrypt(nonce, encrypted, account_id.bytes).decode()
    except InvalidTag:
        return None


def find_step(
    secret: str, account_id: UUID, stored: bytes, code: str, last_step: int | None
) -> int | None:
    """O intervalo do código, ou `None` se ele está errado, venceu ou não é mais novo que o último.

    O anterior e o seguinte também valem, porque o relógio do celular pode estar um pouco fora.
    Com `APP_SECRET` trocado, a chave não abre, e todo código está errado. Um erro 500 aqui diria
    a um invasor que a senha está certa.
    """
    key = decrypt_key(secret, account_id, stored)
    if key is None:
        return None
    now = int(time.time()) // STEP_SECONDS
    totp = pyotp.TOTP(key)
    right = [
        step
        for step in (now - 1, now, now + 1)
        if hmac.compare_digest(totp.generate_otp(step), code)
        and (last_step is None or step > last_step)
    ]
    return max(right, default=None)
