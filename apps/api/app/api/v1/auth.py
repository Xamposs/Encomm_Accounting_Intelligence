"""Authentication skeleton — explicit, minimal boundaries.

The endpoints exist so the routing contract is stable, but the authentication
workflow is deliberately NOT implemented in Phase 1. They respond 501 with the
structured error contract; wiring real login/session management is a later
phase. No credentials are validated or stored here.
"""

from __future__ import annotations

import logging

from encomm_shared.errors import ErrorCode, ErrorDetail, ErrorResponse
from fastapi import APIRouter

from app.schemas.auth import LoginRequest

logger = logging.getLogger("encomm.auth")
router = APIRouter(tags=["auth"])


@router.post("/login", response_model=ErrorResponse, status_code=501, summary="Skeleton only")
async def login(payload: LoginRequest) -> ErrorResponse:
    logger.info("auth login requested but not implemented", extra={"flow": "login"})
    return ErrorResponse(
        error=ErrorDetail(
            code=ErrorCode.NOT_IMPLEMENTED,
            message="Η υπηρεσία αυθεντικοποίησης δεν είναι ακόμη ενεργή.",
        )
    )


@router.get("/me", response_model=ErrorResponse, status_code=501, summary="Skeleton only")
async def me() -> ErrorResponse:
    return ErrorResponse(
        error=ErrorDetail(
            code=ErrorCode.NOT_IMPLEMENTED,
            message="Η υπηρεσία αυθεντικοποίησης δεν είναι ακόμη ενεργή.",
        )
    )