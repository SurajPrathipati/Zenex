from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.ai.router import router as ai_router
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.communities.router import router as communities_router
from app.modules.discovery.router import (
    connections_router,
    discovery_router,
    safety_router,
    skills_router,
)
from app.modules.gamification.router import router as gamification_router
from app.modules.health.router import router as health_router
from app.modules.media.router import router as media_router
from app.modules.messaging.router import router as messaging_router
from app.modules.rooms.router import router as rooms_router
from app.modules.users.router import router as users_router
from app.modules.workspaces.router import router as workspaces_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(media_router)
api_router.include_router(skills_router)
api_router.include_router(discovery_router)
api_router.include_router(connections_router)
api_router.include_router(safety_router)
api_router.include_router(messaging_router)
api_router.include_router(rooms_router)
api_router.include_router(communities_router)
api_router.include_router(workspaces_router)
api_router.include_router(analytics_router)
api_router.include_router(gamification_router)
api_router.include_router(ai_router)
api_router.include_router(admin_router)
