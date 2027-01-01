"""Erros do módulo, a partir de `ApiError`."""

from src.exceptions import ApiError


class InvalidLinkError(ApiError):
    """Vencido, usado ou inventado: a resposta não diz qual dos três."""

    status = 404
    code = "invalid_link"
    title = "This link no longer works"


class EmailTakenError(ApiError):
    status = 409
    code = "email_taken"
    title = "This email already has an account"


class PasswordIsEmailError(ApiError):
    status = 422
    code = "password_is_email"
    title = "The password is the email"


class GuestLimitError(Exception):
    """Só um comando cria convites, então este erro não vira resposta."""
