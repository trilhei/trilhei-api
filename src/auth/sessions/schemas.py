from datetime import datetime
from typing import Literal
from uuid import UUID

from src.auth.schemas import Code, Email, Password
from src.schemas import ApiModel


class SignIn(ApiModel):
    email: Email
    password: Password
    # O campo aparece para todos, e quem não usa o autenticador o deixa vazio
    code: Code | Literal[""] | None = None


class SessionOut(ApiModel):
    id: UUID
    browser: str
    created_at: datetime
    last_used_at: datetime
    current: bool


class SessionList(ApiModel):
    sessions: list[SessionOut]
