"""ImportBatch — the audit trail of one CSV/JSON ingestion run (blueprint §10).

Every upload of external data creates (or reuses, for idempotent re-imports of
the identical file) exactly one batch row under the owning tenant. The batch
records the source file, its SHA-256 checksum and row-level outcome counters;
row-level validation errors are kept in sanitized form (row index + code +
Greek message) only — never raw payloads.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from encomm_domain.enums import ImportBatchStatus
from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class ImportBatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_batches"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Source system: "erp" | "mydata" | "companies" | ... (free-form string).
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    # Entity being imported: "company" | "invoice" | "mydata_record" | "transaction".
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    # SHA-256 hex digest of the uploaded file bytes.
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)

    status: Mapped[ImportBatchStatus] = mapped_column(
        Enum(
            ImportBatchStatus,
            name="import_batch_status",
            native_enum=False,
            length=21,  # longest value: "completed_with_errors"
        ),
        nullable=False,
        default=ImportBatchStatus.PENDING,
    )
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    imported_rows: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    rejected_rows: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # Must be timezone-aware UTC to match the TIMESTAMPTZ column.
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Sanitized list of {row, code, message} entries — never raw row payloads.
    error_summary: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )