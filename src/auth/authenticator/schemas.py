from src.auth.schemas import Code, Password
from src.schemas import ApiModel


class NewKey(ApiModel):
    password: Password


class KeyOut(ApiModel):
    """A chave só aparece aqui, uma vez."""

    key: str
    uri: str


class TurnOn(ApiModel):
    code: Code
