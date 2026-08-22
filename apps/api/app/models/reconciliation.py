"""ReconciliationRun / ReconciliationResult — deterministic ERP ↔ myDATA
matching outputs (blueprint §11).

The run carries counters per reconciliation status plus the rule-pack version
that produced it; results are one row per ERP invoice (plus one row per
unmatched myDATA record with a NULL invoice_id). Amounts stay Decimal.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from encomm_domain.enums import ReconciliationRunStatus, ReconciliationStatus, enum_values
from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class ReconciliationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reconciliation_runs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # NULL for tenant-wide demo runs; always set for company-scoped runs.
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    status: Mapped[ReconciliationRunStatus] = mapped_column(
        Enum(
            ReconciliationRunStatus,
            name="reconciliation_run_status",
            native_enum=False,
            length=20,
            values_callable=enum_values,
        ),
        nullable=False,
        default=ReconciliationRunStatus.RUNNING,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rule_pack_version: Mapped[str] = mapped_column(String(50), nullable=False)
    total_erp_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_mydata_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Per-status counters: {"matched": N, "missing_in_mydata": N, ...}
    counters: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    error_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )


class ReconciliationResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reconciliation_results"
    __table_args__ = (
        UniqueConstraint("run_id", "invoice_id", name="uq_reconciliation_results_run_invoice"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    mydata_record_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("mydata_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[ReconciliationStatus] = mapped_column(
        Enum(
            ReconciliationStatus,
            name="reconciliation_status",
            native_enum=False,
            length=32,
            values_callable=enum_values,
        ),
        nullable=False,
        index=True,
    )
    # "mark_exact" | "uid_exact" | "composite" | null (no match found).
    match_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    amount_difference: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    vat_difference: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )