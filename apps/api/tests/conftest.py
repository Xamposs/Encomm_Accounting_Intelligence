from __future__ import annotations

import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.models.tenant import Tenant


def test_settings() -> Settings:
    """Hermetic test settings: in-memory SQLite + an unreachable Redis port so
    the health endpoint deterministically reports redis 'unavailable'."""
    return Settings(
        environment="test",
        log_level="warning",
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://127.0.0.1:6399/0",
        cors_origins=["http://localhost:3000"],
        # Hermetic: never inherit a demo tenant id from the repo .env.
        dev_tenant_id=None,
    )


@pytest.fixture(scope="session")
def app():
    return create_app(test_settings())


@pytest.fixture
def client(app):
    # The TestClient context manager runs the lifespan (engine + redis state).
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
async def db_session():
    """Async SQLite session with the full schema, isolated per test."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", poolclass=StaticPool
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


# ---------------------------------------------------------------------------
# API-level fixtures: an async ASGI client over the same in-memory database
# used by the endpoints, and pre-seeded tenants for isolation tests.
# ---------------------------------------------------------------------------

@pytest.fixture
async def api_app():
    """App with lifespan run and full schema created on its own engine."""
    app = create_app(test_settings())
    async with app.router.lifespan_context(app):
        async with app.state.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield app


@pytest.fixture
async def api_client(api_app):
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        yield client


@pytest.fixture
async def tenants(api_app):
    """Two tenants (A and B) with stable ids; tests exercise isolation."""
    factory: async_sessionmaker = api_app.state.session_factory
    async with factory() as session:
        tenant_a = Tenant(name="Λογιστικό Γραφείο Άλφα", tax_id="099000001")
        tenant_b = Tenant(name="Λογιστικό Γραφείο Βήτα", tax_id="099000002")
        session.add_all([tenant_a, tenant_b])
        await session.commit()
        await session.refresh(tenant_a)
        await session.refresh(tenant_b)
        return {"a": tenant_a.id, "b": tenant_b.id}


def tenant_header(tenant_id: uuid.UUID) -> dict[str, str]:
    return {"X-Encomm-Tenant-Id": str(tenant_id)}