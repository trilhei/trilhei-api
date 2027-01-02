"""Uma chave para cada uso, todas a partir de APP_SECRET."""

import hashlib
import hmac


def derive(secret: str, purpose: str, value: str = "") -> bytes:
    """Com usos separados, descobrir o resultado de um não ajuda no outro."""
    return hmac.digest(secret.encode(), f"{purpose}:{value}".encode(), hashlib.sha256)
