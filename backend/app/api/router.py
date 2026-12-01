"""Versioned entry point for business API routes."""

from fastapi import APIRouter

from backend.app.api.auth import auth_router, workspace_router
from backend.app.api.datasets import dataset_router
from backend.app.api.model_configs import model_config_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(dataset_router)
api_router.include_router(model_config_router)
api_router.include_router(auth_router)
api_router.include_router(workspace_router)
