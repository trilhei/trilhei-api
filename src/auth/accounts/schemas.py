from datetime import datetime
from typing import Literal

from src.auth.constants import Role
from src.auth.schemas import Email, NewPassword, OptionalCode, Password, Token
from src.schemas import ApiModel


class NewAccount(ApiModel):
    token: Token
    email: Email
    password: NewPassword
    privacy_accepted: Literal[True]
    adult_confirmed: Literal[True]


class AccountOut(ApiModel):
    email: str
    role: Role
    authenticator_on: bool


class AccountExport(AccountOut):
    """O que o servidor guarda da pessoa, sem o que é segredo."""

    created_at: datetime
    privacy_accepted_at: datetime | None
    adult_confirmed_at: datetime | None


class AccountDeletion(ApiModel):
    password: Password
    code: OptionalCode = None
