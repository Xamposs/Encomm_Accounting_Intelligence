"""Evidence endpoint schemas — full (sanitized) view of one ERP invoice or
myDATA record for drill-down from a finding (blueprint §19/§21)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class InvoiceDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    source: str
    source_external_id: str | None
    mark: str | None
    uid: str | None
    issuer_tax_id: str
    receiver_tax_id: str
    invoice_type: str
    issue_date: date
    net_amount: Decimal
    vat_amount: Decimal
    gross_amount: Decimal
    currency: str
    classification_code: str | None
    status: str | None
    raw_payload_checksum: str | None
    created_at: datetime


class MyDataRecordDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    source: str
    source_external_id: str | None
    mark: str
    uid: str | None
    record_type: str
    issue_date: date
    issuer_tax_id: str
    receiver_tax_id: str
    net_amount: Decimal
    vat_amount: Decimal
    gross_amount: Decimal
    classification: str | None
    fetched_at: datetime | None
    created_at: datetime