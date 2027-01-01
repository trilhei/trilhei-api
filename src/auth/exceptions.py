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


class AuthenticatorRequiredError(ApiError):
    """A sessão da pessoa responsável só serve para ligar o autenticador."""

    status = 403
    code = "authenticator_required"
    title = "Turn on the authenticator first"


class AuthenticatorAlreadyOnError(ApiError):
    status = 409
    code = "authenticator_already_on"
    title = "The authenticator is already on"


class AuthenticatorWithoutKeyError(ApiError):
    status = 409
    code = "authenticator_without_key"
    title = "Ask for a key first"


# Os erros daqui para baixo são só dos comandos, e não viram resposta
class GuestLimitError(Exception):
    """As vagas de convidado acabaram."""


class AccountExistsError(Exception):
    """Já existe a conta responsável, ou uma conta com o e-mail dela."""


class AccountNotFoundError(Exception):
    """Nenhuma conta tem este e-mail."""
