"""Shared FastAPI dependencies.

The **tenant-context boundary** lives here: every endpoint resolves its tenant
through `get_tenant_context` and every query/service call scopes data by the
returned `tenant_id`. Tenant ownership is NEVER accepted from a request body —
only from this dependency.

## Development-only demo resolution (Phase 2A)

- `ENCOMM_ENVIRONMENT=development` (default) AND the request carries an
  `X-Encomm-Tenant-Id` header → that tenant is used (must exist, else 404).
- `ENCOMM_ENVIRONMENT=development` AND `ENCOMM_DEV_TENANT_ID` is set → that
  tenant is used when the header is absent.
- `ENCOMM_ENVIRONMENT=production` → **fail closed**: 403 until a real
  authentication/user-resolution layer replaces this dependency.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.tenant import Tenant

__all__ = ["Settings", "TenantContext", "get_settings", "get_tenant_context"]

DbSession = Annotated[AsyncSession, Depends(get_db)]


class TenantContext(BaseModel):
    """Resolved tenant identity for the current request."""

    tenant_id: uuid.UUID
    resolution: Literal["dev_header", "dev_config"] | None = None


async def get_tenant_context(
    request: Request,
    db: DbSession,
) -> TenantContext:
    """Resolve the active tenant. Fails closed in production configuration."""
    settings: Settings = request.app.state.settings

    if settings.environment == "production":
        # No production authentication exists yet — never silently pick a
        # tenant for real traffic. Replace this branch when auth lands.
        raise HTTPException(
            status_code=403,
            detail="Η πρόσβαση απαιτεί έλεγχο ταυτότητας χρήστη.",
        )

    header = request.headers.get("X-Encomm-Tenant-Id")
    resolution: Literal["dev_header", "dev_config"] | None = None
    if header:
        try:
            tenant_id = uuid.UUID(header.strip())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Μη έγκυρο αναγνωριστικό ενοικιαστή στην κεφαλίδα X-Encomm-Tenant-Id.",
            ) from None
        resolution = "dev_header"
    elif settings.dev_tenant_id is not None:
        try:
            tenant_id = uuid.UUID(settings.dev_tenant_id)
        except ValueError:
            raise HTTPException(
                status_code=500,
                detail="Μη έγκυρη ρύθμιση ENCOMM_DEV_TENANT_ID.",
            ) from None
        resolution = "dev_config"
    else:
        raise HTTPException(
            status_code=403,
            detail="Δεν έχει οριστεί ενοικιαστής για το περιβάλλον ανάπτυξης.",
        )

    tenant = await db.get(Tenant, tenant_id)
    if tenant is None:
        # 404 (not 403) — do not leak that a tenant identifier exists or not.
        raise HTTPException(status_code=404, detail="Ο ενοικιαστής δεν βρέθηκε.")

    return TenantContext(tenant_id=tenant_id, resolution=resolution)