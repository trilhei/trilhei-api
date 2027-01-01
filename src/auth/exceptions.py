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


class WrongCredentialsError(ApiError):
    """Senha errada, e-mail sem conta ou conta sem senha: a resposta não diz qual."""

    status = 401
    code = "wrong_credentials"
    title = "Wrong email, password or code"


class TooManyAttemptsError(ApiError):
    status = 429
    code = "too_many_attempts"
    title = "Too many attempts"


class NoSessionError(ApiError):
    status = 401
    code = "no_session"
    title = "No open session"


class SessionNotFoundError(ApiError):
    status = 404
    code = "session_not_found"
    title = "Session not found"


class GuestLimitError(Exception):
    """Só um comando cria convites, então este erro não vira resposta."""
