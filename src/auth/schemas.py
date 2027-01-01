"""Campos que se repetem nas entradas da conta."""

from typing import Annotated

from pydantic import AfterValidator, Field, SecretStr, StringConstraints
from pydantic_core import PydanticCustomError

from src.auth import passwords

# Um caractere de controle passaria pelo formato, e o banco não guarda o nulo
PART = r"[^@\s\x00-\x1f\x7f]+"

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=rf"^{PART}@{PART}\.{PART}$"
    ),
]

Token = Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"^[\w-]+$")]


def check_password(password: SecretStr) -> SecretStr:
    text = password.get_secret_value()
    # O JSON aceita metade de um caractere, e a conta do hash pararia nele
    if any("\ud800" <= letter <= "\udfff" for letter in text):
        raise PydanticCustomError("string_unicode", "Invalid character")
    if passwords.is_repeated(text):
        raise PydanticCustomError("password_repeated", "Too few different characters")
    return password


NewPassword = Annotated[
    SecretStr,
    Field(min_length=passwords.MIN_LENGTH, max_length=passwords.MAX_LENGTH),
    AfterValidator(check_password),
]
