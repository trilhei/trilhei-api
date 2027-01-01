from typing import Literal

from src.auth.constants import Role
from src.auth.schemas import Email, NewPassword, Token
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
