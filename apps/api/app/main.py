"""FastAPI application factory.

Lifespan owns long-lived resources (async engine, Redis client) on
`app.state`; health checks and future endpoints consume them through request
state — this keeps the app fully constructible with test settings.
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.logging import setup_logging
from app.db.session import build_engine
from app.schemas.health import LivenessResponse

logger = logging.getLogger("encomm.http")


class RequestLoggingMiddleware:
    """Log method/path/status/duration only — never bodies or query strings."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status_holder: dict[str, int] = {}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
            await send(message)

        await self.app(scope, receive, send_wrapper)
        duration_ms = round((time.perf_counter() - started) * 1000, 1)
        logger.info(
            "http request completed",
            extra={
                "request_method": scope.get("method"),
                "request_path": scope.get("path"),
                "response_status": status_holder.get("status", 0),
                "duration_ms": duration_ms,
            },
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    engine = build_engine(settings.database_url)
    app.state.engine = engine
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.state.redis_client = redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    yield
    await app.state.redis_client.aclose()
    await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title="ENCOMM Accounting Intelligence API",
        description=(
            "Read-first intelligence layer over Greek accounting ERPs "
            "(Phase 1 foundation)."
        ),
        version=settings.version,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware)

    @app.get("/health", response_model=LivenessResponse, tags=["system"])
    async def liveness() -> LivenessResponse:
        """Process liveness — no external dependencies."""
        return LivenessResponse(
            status="ok", service=settings.app_name, version=settings.version
        )

    @app.get("/", include_in_schema=False, tags=["system"])
    async def root() -> JSONResponse:
        return JSONResponse(
            {"service": settings.app_name, "version": settings.version, "docs": "/docs"}
        )

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()