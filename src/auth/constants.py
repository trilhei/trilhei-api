from datetime import timedelta
from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    GUEST = "guest"


class LinkKind(StrEnum):
    INVITATION = "invitation"
    PASSWORD = "password"  # noqa: S105 - o tipo do link, e não uma senha


MAX_GUESTS = 10
INVITATION_LIFETIME = timedelta(days=7)
PASSWORD_LINK_LIFETIME = timedelta(hours=1)
# Cada recusa conta a quem tem o convite que aquele e-mail já tem conta
MAX_REFUSALS = 5

SESSION_COOKIE = "__Host-session"
SESSION_LIFETIME = timedelta(days=30)
SESSION_IDLE_LIMIT = timedelta(days=7)
# Quem é responsável e ainda não ligou o autenticador só tem este tempo, e só para ligá-lo
LIMITED_SESSION_LIFETIME = timedelta(minutes=10)
# O último uso muda no máximo uma vez neste tempo, para ler não virar gravar a cada pedido
LAST_USE_PRECISION = timedelta(hours=1)

FREE_ATTEMPTS = 5
FIRST_WAIT = timedelta(minutes=1)
LONGEST_WAIT = timedelta(minutes=15)
ATTEMPTS_LIFETIME = timedelta(days=1)

AUTHENTICATOR_ISSUER = "Trilhei"
