"""Versioned entry point for business API routes."""

from fastapi import APIRouter

from backend.app.api.datasets import dataset_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(dataset_router)
