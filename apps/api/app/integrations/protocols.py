"""External integration contracts (blueprint §9).

Phase 1 declares the adapter interfaces only — no implementations, no
provider-specific logic. Real ERP/myDATA connectors (mock CSV adapters first,
provider connectors later) implement these Protocols without touching the
core domain. External systems are always behind adapters; the client ERP
remains the system of record and ENCOMM stays read-first.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ExternalCompany:
    external_id: str
    tax_id: str
    legal_name: str
    trade_name: str | None = None
    legal_form: str | None = None
    activity_codes: list[str] = field(default_factory=list)
    vat_regime: str | None = None
    tax_office: str | None = None


@dataclass(frozen=True, slots=True)
class ExternalInvoice:
    external_id: str
    company_id: str
    mark: str | None = None
    uid: str | None = None
    issuer_tax_id: str | None = None
    receiver_tax_id: str | None = None
    invoice_type: str | None = None
    issue_date: datetime | None = None
    net_amount: float = 0.0
    vat_amount: float = 0.0
    gross_amount: float = 0.0
    currency: str = "EUR"
    classification_code: str | None = None
    status: str | None = None


@dataclass(frozen=True, slots=True)
class ExternalTransaction:
    external_id: str
    company_id: str
    transaction_type: str | None = None
    date: datetime | None = None
    amount: float = 0.0
    vat_amount: float = 0.0
    counterparty_tax_id: str | None = None
    category: str | None = None
    reference: str | None = None


@dataclass(frozen=True, slots=True)
class ExternalMyDataRecord:
    mark: str
    uid: str | None = None
    company_id: str = ""
    record_type: str | None = None
    issue_date: datetime | None = None
    issuer_tax_id: str | None = None
    receiver_tax_id: str | None = None
    net_amount: float = 0.0
    vat_amount: float = 0.0
    gross_amount: float = 0.0
    classification: str | None = None
    fetched_at: datetime | None = None


class ERPAdapter(Protocol):
    """Read-only ERP access. Never write back to the ERP from ENCOMM."""

    async def list_companies(self) -> list[ExternalCompany]: ...

    async def fetch_invoices(self, company_id: str, since: datetime) -> list[ExternalInvoice]: ...

    async def fetch_transactions(
        self, company_id: str, since: datetime
    ) -> list[ExternalTransaction]: ...


class MyDataAdapter(Protocol):
    """Read-only myDATA access (AADE REST API behind this interface)."""

    async def fetch_documents(
        self, company_id: str, since: datetime
    ) -> list[ExternalMyDataRecord]: ...

    async def fetch_classifications(
        self, company_id: str, since: datetime
    ) -> list[ExternalMyDataRecord]: ...