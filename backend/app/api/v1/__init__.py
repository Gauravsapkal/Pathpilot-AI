from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.ai import router as ai_router
from app.api.v1.assessments import router as assessments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.careers import router as careers_router
from app.api.v1.health import router as health_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.prep import router as prep_router
from app.api.v1.profiles import public_portfolio_router
from app.api.v1.profiles import router as profiles_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.roadmaps import router as roadmaps_router
from app.api.v1.tpo import router as tpo_router
from app.api.v1.users import router as users_router
from app.api.v1.ws import router as ws_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(tpo_router)
api_v1_router.include_router(profiles_router)
api_v1_router.include_router(public_portfolio_router)
api_v1_router.include_router(assessments_router)
api_v1_router.include_router(careers_router)
api_v1_router.include_router(recommendations_router)
api_v1_router.include_router(roadmaps_router)
api_v1_router.include_router(jobs_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(ws_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(prep_router)
api_v1_router.include_router(admin_router)
