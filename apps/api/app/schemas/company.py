"""Company API schemas (blueprint §7 ClientCompany surface).

Base company data only — the Digital Twin aggregation is a later phase.
All timestamps are UTC; the frontend renders them in Europe/Athens.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from encomm_domain.enums import CompanyStatus, RiskLevel
from encomm_shared.pagination import Page
from pydantic import BaseModel, ConfigDict, Field


class CompanyBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str | None = None
    tax_id: str
    legal_name: str
    trade_name: str | None = None
    legal_form: str | None = None
    activity_codes: list[str] | None = None
    vat_regime: str | None = None
    tax_office: str | None = None
    status: CompanyStatus
    risk_level: RiskLevel
    risk_score: int = Field(ge=0, le=100)
    audit_readiness_score: int | None = Field(default=None, ge=0, le=100)
    created_at: datetime
    updated_at: datetime


class CompanyListItem(CompanyBase):
    """One row of the portfolio list."""


class CompanyDetail(CompanyBase):
    """Base company record for the detail endpoint (no Digital Twin yet)."""


class CompanyListResponse(Page[CompanyListItem]):
    """Paginated portfolio list (items + total + limit + offset)."""


def company_to_payload(company: Any) -> CompanyBase:
    """Serialize an ORM ClientCompany to a JSON-safe dict."""
    return CompanyBase.model_validate(company)