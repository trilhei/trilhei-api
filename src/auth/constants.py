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
# Cada recusa conta a quem tem o convite que aquele e-mail já tem conta
MAX_REFUSALS = 5
