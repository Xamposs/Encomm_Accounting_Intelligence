"""Digital Twin + financial summary API schemas (blueprint §8/§21)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DigitalTwinResponse(BaseModel):
    """Computed twin — identity, period, financials, reconciliation, risk."""

    company: dict[str, Any]
    period: dict[str, Any]
    financial_summary: dict[str, Any]
    reconciliation: dict[str, Any]
    risk: dict[str, Any]
    audit_readiness: dict[str, Any]
    last_reconciliation_at: datetime | None
    data_limitations: list[str]


class FinancialSummaryResponse(BaseModel):
    company_id: uuid.UUID
    period: dict[str, Any]
    financial_summary: dict[str, Any]