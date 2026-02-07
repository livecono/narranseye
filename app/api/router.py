"""API router aggregating all endpoint routers."""

from fastapi import APIRouter

from app.api.endpoints.config import router as config_router
from app.api.endpoints.feedback import router as feedback_router
from app.api.endpoints.health import router as health_router
from app.api.endpoints.review import router as review_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(review_router)
api_router.include_router(feedback_router)
api_router.include_router(config_router)
