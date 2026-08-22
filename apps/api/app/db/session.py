"""Async engine/session plumbing.

Connection targets come from typed settings; anything else (pool sizing,
drivers) stays here so application code only ever sees an AsyncSession.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool


def build_engine(database_url: str):
    """Create an async engine. In-memory SQLite (tests) needs a static pool."""
    kwargs = {}
    if database_url.startswith("sqlite"):
        kwargs["poolclass"] = StaticPool
    return create_async_engine(database_url, pool_pre_ping=True, **kwargs)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a tenant-scoped (future) database session."""
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session