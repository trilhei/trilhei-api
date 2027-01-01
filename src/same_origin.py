from fastapi import Request

from src.config import Settings
from src.exceptions import ApiError


class NotFromAppError(ApiError):
    status = 403
    code = "not_from_app"
    title = "This request did not come from the app"


async def require_app(request: Request) -> None:
    """Recusa a gravação pedida por outro site, que usaria o cookie da pessoa sem ela saber.

    `Sec-Fetch-Site` é escrito pelo navegador, e uma página não consegue mudá-lo.
    """
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    settings: Settings = request.app.state.settings
    site = request.headers.get("Sec-Fetch-Site")
    if site is None:
        origin = request.headers.get("Origin")
        allowed = origin is not None and origin == settings.app_url
    else:
        allowed = site == "same-origin"
    if not allowed:
        raise NotFromAppError
