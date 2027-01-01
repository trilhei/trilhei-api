from datetime import datetime
from uuid import UUID

from src.auth.schemas import Email, OptionalCode, Password
from src.schemas import ApiModel


class SignIn(ApiModel):
    email: Email
    password: Password
    code: OptionalCode = None


class SessionOut(ApiModel):
    id: UUID
    browser: str
    created_at: datetime
    last_used_at: datetime
    current: bool


class SessionList(ApiModel):
    sessions: list[SessionOut]
