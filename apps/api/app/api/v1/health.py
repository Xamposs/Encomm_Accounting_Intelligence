"""Deep health check: API process, PostgreSQL connectivity, Redis connectivity.

The endpoint always answers 200 so orchestrators and the frontend can read a
structured `status` field ("ok" | "degraded") instead of depending on HTTP
error handling. Failures never leak internals — the full exception is logged,
the response carries a generic hint only.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.core.config import Settings
from app.schemas.health import HealthResponse, ServiceCheck

logger = logging.getLogger("encomm.health")
router = APIRouter(tags=["health"])

_CHECK_TIMEOUT_SECONDS = 2.0


def _now() -> datetime:
    return datetime.now(UTC)


async def _check_api(settings: Settings) -> ServiceCheck:
    return ServiceCheck(
        name="api",
        status="ok",
        latency_ms=0.0,
        checked_at=_now(),
    )


async def _check_postgresql(request: Request) -> ServiceCheck:
    started = time.perf_counter()
    try:
        async with asyncio.timeout(_CHECK_TIMEOUT_SECONDS):
            async with request.app.state.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        return ServiceCheck(
            name="postgresql",
            status="ok",
            latency_ms=_latency_ms(started),
            checked_at=_now(),
        )
    except Exception as exc:  # noqa: BLE001 - report any connectivity failure
        logger.warning(
            "postgresql health check failed",
            exc_info=True,
            extra={"error": type(exc).__name__},
        )
        return ServiceCheck(
            name="postgresql",
            status="unavailable",
            message="postgresql check failed",
            checked_at=_now(),
        )


async def _check_redis(request: Request) -> ServiceCheck:
    started = time.perf_counter()
    try:
        async with asyncio.timeout(_CHECK_TIMEOUT_SECONDS):
            await request.app.state.redis_client.ping()
        return ServiceCheck(
            name="redis",
            status="ok",
            latency_ms=_latency_ms(started),
            checked_at=_now(),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "redis health check failed",
            exc_info=True,
            extra={"error": type(exc).__name__},
        )
        return ServiceCheck(
            name="redis",
            status="unavailable",
            message="redis check failed",
            checked_at=_now(),
        )


@router.get("/health", response_model=HealthResponse)
async def api_health(request: Request) -> HealthResponse:
    settings: Settings = request.app.state.settings
    checks = [
        await _check_api(settings),
        await _check_postgresql(request),
        await _check_redis(request),
    ]
    status = "ok" if all(check.status == "ok" for check in checks) else "degraded"
    return HealthResponse(
        status=status,
        version=settings.version,
        checks={check.name: check for check in checks},
    )


def _latency_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)