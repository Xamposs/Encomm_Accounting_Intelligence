"""Versioned API router — everything hangs under /api/v1."""

from fastapi import APIRouter

from app.api.v1 import auth, companies, evidence, findings, health, imports

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router, prefix="/auth")
api_router.include_router(companies.router)
api_router.include_router(imports.router)
api_router.include_router(findings.router)
api_router.include_router(evidence.router)