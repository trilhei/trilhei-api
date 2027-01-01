"""Junta os endereços da conta."""

from fastapi import APIRouter

from src.auth.accounts.router import router as accounts_router
from src.auth.links.router import router as links_router
from src.auth.sessions.router import router as sessions_router

router = APIRouter()
router.include_router(links_router)
router.include_router(accounts_router)
router.include_router(sessions_router)
