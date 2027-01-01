"""Campos que se repetem nas entradas da conta."""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, SecretStr, StringConstraints
from pydantic_core import PydanticCustomError

from src.auth import passwords

# Um caractere de controle passaria pelo formato, e o banco não guarda o nulo
PART = r"[^@\s\x00-\x1f\x7f]+"

MAX_EMAIL = 254


def refuse_long(email: str) -> str:
    """Confere de novo, porque algumas letras viram duas em minúsculas e não caberiam no banco."""
    if len(email) > MAX_EMAIL:
        raise PydanticCustomError("string_too_long", "Too long")
    return email


Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=MAX_EMAIL,
        pattern=rf"^{PART}@{PART}\.{PART}$",
    ),
    AfterValidator(refuse_long),
]

Token = Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"^[\w-]+$")]

# O aplicativo costuma mostrar o código com um espaço no meio
Code = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{3} ?[0-9]{3}$"),
    AfterValidator(lambda code: code.replace(" ", "")),
]

# O campo aparece para todos, e quem não usa o autenticador o deixa vazio
OptionalCode = Code | Literal[""] | None


def refuse_half_characters(password: SecretStr) -> SecretStr:
    """O JSON aceita metade de um caractere, e a conta do hash pararia nele."""
    if any("\ud800" <= letter <= "\udfff" for letter in password.get_secret_value()):
        raise PydanticCustomError("string_unicode", "Invalid character")
    return password


def refuse_repeated(password: SecretStr) -> SecretStr:
    if passwords.is_repeated(password.get_secret_value()):
        raise PydanticCustomError("password_repeated", "Too few different characters")
    return password


# A senha de quem entra. As regras de uma senha nova não entram aqui, para poderem mudar
Password = Annotated[
    SecretStr, Field(max_length=passwords.MAX_LENGTH), AfterValidator(refuse_half_characters)
]
NewPassword = Annotated[
    Password, Field(min_length=passwords.MIN_LENGTH), AfterValidator(refuse_repeated)
]
