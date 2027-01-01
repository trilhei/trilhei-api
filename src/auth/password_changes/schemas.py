from src.auth.schemas import NewPassword, Token
from src.schemas import ApiModel


class PasswordChange(ApiModel):
    token: Token
    password: NewPassword
