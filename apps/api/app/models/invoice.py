"""Invoice — an ERP document ingested from the source of record (blueprint §7).

The ERP stays the system of record; this table is ENCOMM's normalized,
tenant-scoped copy used by reconciliation and analytics. Monetary columns are
exact Numeric(18,2); issue_date is a calendar business date (not an instant).
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import IngestionMetadataMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Invoice(UUIDPrimaryKeyMixin, IngestionMetadataMixin, TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "source", "source_external_id",
            name="uq_invoices_tenant_source_external",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    mark: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    uid: Mapped[str | None] = mapped_column(String(64), nullable=True)
    issuer_tax_id: Mapped[str] = mapped_column(String(20), nullable=False)
    receiver_tax_id: Mapped[str] = mapped_column(String(20), nullable=False)
    invoice_type: Mapped[str] = mapped_column(String(100), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    net_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    vat_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="EUR", server_default="EUR"
    )
    classification_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # ERP-level document lifecycle ("issued" | "paid" | "canceled" | ...).
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)