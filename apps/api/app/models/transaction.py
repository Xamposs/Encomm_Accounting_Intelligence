"""AccountingTransaction — a journal/ledger line from the ERP (blueprint §7).

`transaction_date` is timezone-aware (UTC storage; Europe/Athens display).
The reference column links the line to its source document (e.g. an invoice
external id) when the ERP provides one — this is the natural join key used by
later reconciliation phases.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import IngestionMetadataMixin, TimestampMixin, UUIDPrimaryKeyMixin


class AccountingTransaction(UUIDPrimaryKeyMixin, IngestionMetadataMixin, TimestampMixin, Base):
    __tablename__ = "accounting_transactions"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "source", "source_external_id",
            name="uq_accounting_transactions_tenant_source_external",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("client_companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    transaction_type: Mapped[str] = mapped_column(String(100), nullable=False)
    transaction_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    vat_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    counterparty_tax_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # ERP document number / invoice reference this journal line belongs to.
    reference: Mapped[str | None] = mapped_column(String(200), nullable=True)