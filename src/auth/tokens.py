"""Códigos sorteados, como o de um link."""

import hashlib
import secrets


def create_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Um hash rápido basta: o código tem 256 bits sorteados, e ninguém o adivinha."""
    return hashlib.sha256(token.encode()).hexdigest()
