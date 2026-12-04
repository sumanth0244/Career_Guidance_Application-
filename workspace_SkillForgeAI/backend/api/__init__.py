"""API routes package."""
from api.auth import router as auth_router
from api.profile import router as profile_router
from api.conversation import router as conversation_router
from api.agent_status import router as agent_status_router
from api.resume import router as resume_router
from api.games import router as games_router
from api.assessment import router as assessment_router

__all__ = [
    "auth_router",
    "profile_router",
    "conversation_router",
    "agent_status_router",
    "resume_router",
    "games_router",
    "assessment_router",
]