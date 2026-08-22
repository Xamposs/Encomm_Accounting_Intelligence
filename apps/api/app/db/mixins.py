"""Shared column mixins: UUID primary keys, UTC timestamps and ingestion
metadata.

All business timestamps are stored as timezone-aware UTC (`timestamptz`);
Europe/Athens is only ever a display-timezone concern (see encomm_domain
conventions and the frontend).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class IngestionMetadataMixin:
    """Per-record ingestion metadata mandated by blueprint §10.

    Every external record carries: source, external ID (when applicable), the
    original (sanitized) raw payload, its SHA-256 checksum, the owning import
    batch, and an explicit ingest timestamp. `raw_payload` is JSONB on
    PostgreSQL and JSON elsewhere (SQLite tests); full raw payloads are never
    logged or surfaced in errors.
    """

    source: Mapped[str] = mapped_column(String(50), nullable=False)
    source_external_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    raw_payload_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )