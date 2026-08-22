"""Finding API schemas (blueprint §21 Findings)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from encomm_domain.enums import FindingSeverity, FindingStatus
from encomm_shared.pagination import Page
from pydantic import BaseModel, ConfigDict


class FindingItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    rule_code: str
    rule_version: int
    type: str
    severity: FindingSeverity
    title: str
    description: str
    evidence: dict[str, Any] | None
    confidence: Decimal | None
    status: FindingStatus
    assigned_to: str | None
    fingerprint: str
    detected_at: datetime
    reviewed_at: datetime | None
    resolved_at: datetime | None


class FindingListResponse(Page[FindingItem]):
    """Tenant-scoped, filterable findings page."""