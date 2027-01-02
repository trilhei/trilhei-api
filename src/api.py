from fastapi import APIRouter, Depends

from src.auth.router import router as auth_router
from src.same_origin import require_app

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_app)])

# Separado, porque só entra na aplicação com ACCOUNTS_ENABLED
accounts_router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_app)])
accounts_router.include_router(auth_router)
