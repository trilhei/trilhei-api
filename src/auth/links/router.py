from fastapi import APIRouter

from src.auth.links import service
from src.auth.links.schemas import LinkCheck, LinkStatus
from src.database import DbSession

router = APIRouter(prefix="/link-checks", tags=["links"])


# POST, para o código ir no corpo. Em um endereço, ele ficaria nos registros da hospedagem
@router.post("")
async def check_link(body: LinkCheck, session: DbSession) -> LinkStatus:
    return LinkStatus(kind=(await service.find_link(session, body.token)).kind)
