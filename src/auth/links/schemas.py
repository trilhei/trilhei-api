from src.auth.constants import LinkKind
from src.auth.schemas import Token
from src.schemas import ApiModel


class LinkCheck(ApiModel):
    token: Token


class LinkStatus(ApiModel):
    kind: LinkKind
