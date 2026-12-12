from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.games import router as games_router
from app.api.v1.sports import router as sports_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(sports_router)
api_router.include_router(games_router)

