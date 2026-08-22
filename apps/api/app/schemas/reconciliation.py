"""Reconciliation API schemas (blueprint §21 Reconciliation)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from encomm_domain.enums import ReconciliationRunStatus, ReconciliationStatus, RiskLevel
from encomm_shared.pagination import Page
from pydantic import BaseModel, ConfigDict, Field


class ReconcileResponse(BaseModel):
    """POST /companies/{id}/reconcile payload."""

    run_id: uuid.UUID
    status: ReconciliationRunStatus
    counters: dict[str, int]
    findings_created: int
    findings_updated: int
    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    duration: float


class ReconciliationRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: ReconciliationRunStatus
    started_at: datetime
    completed_at: datetime | None
    rule_pack_version: str
    total_erp_records: int
    total_mydata_records: int
    counters: dict[str, int] | None
    error_summary: dict[str, Any] | None


class ReconciliationResultItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    status: ReconciliationStatus
    invoice_id: uuid.UUID | None
    mydata_record_id: uuid.UUID | None
    match_method: str | None
    confidence: Decimal | None
    amount_difference: Decimal | None
    vat_difference: Decimal | None
    evidence: dict[str, Any] | None
    created_at: datetime


class ReconciliationListResponse(Page[ReconciliationResultItem]):
    """Latest run summary + paginated results for one company."""

    latest_run: ReconciliationRunSummary | None