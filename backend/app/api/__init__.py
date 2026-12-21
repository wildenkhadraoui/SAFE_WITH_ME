"""API router package."""

from fastapi import APIRouter

from app.api.admin import router as admin_router
from app.api.agents import router as agents_router
from app.api.ai import router as ai_router
from app.api.ai_eval import router as ai_eval_router
from app.api.auth import router as auth_router
from app.api.datasets import router as datasets_router
from app.api.detection import router as detection_router
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.incidents import router as incidents_router
from app.api.integrations import router as integrations_router
from app.api.intelligence import router as intelligence_router
from app.api.operations import router as operations_router
from app.api.rag import router as rag_router
from app.api.system import router as system_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(admin_router)
api_router.include_router(system_router)
api_router.include_router(events_router)
api_router.include_router(agents_router)
api_router.include_router(integrations_router)
api_router.include_router(detection_router)
api_router.include_router(incidents_router)
api_router.include_router(operations_router)
api_router.include_router(intelligence_router)
api_router.include_router(ai_router)
api_router.include_router(ai_eval_router)
api_router.include_router(rag_router)
api_router.include_router(datasets_router)
