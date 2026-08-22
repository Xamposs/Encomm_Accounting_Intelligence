"""MyDataRecord — a myDATA (ΑΑΔΕ) document as received through the mock
adapter (blueprint §7).

`mark` is the myDATA registry number and is the per-tenant idempotency key for
re-ingestion. `fetched_at` records when the record was pulled from myDATA
(right side of the ingestion pipeline); amounts are exact Numeric(18,2).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import IngestionMetadataMixin, TimestampMixin, UUIDPrimaryKeyMixin


class MyDataRecord(UUIDPrimaryKeyMixin, IngestionMetadataMixin, TimestampMixin, Base):
    __tablename__ = "mydata_records"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "source", "mark",
            name="uq_mydata_records_tenant_source_mark",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    mark: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    uid: Mapped[str | None] = mapped_column(String(64), nullable=True)
    record_type: Mapped[str] = mapped_column(String(100), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    issuer_tax_id: Mapped[str] = mapped_column(String(20), nullable=False)
    receiver_tax_id: Mapped[str] = mapped_column(String(20), nullable=False)
    net_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    vat_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    # ΑΑΔΕ classification code (e.g. "102", "301").
    classification: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # When the record was pulled from the myDATA service (source timestamp).
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)