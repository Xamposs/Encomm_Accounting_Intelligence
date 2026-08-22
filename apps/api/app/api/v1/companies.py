"""Company portfolio + reconciliation + Digital Twin API (blueprint §21).

Tenant-scoped read endpoints with server-side pagination, search, filters and
a strict sort allowlist. Cross-tenant detail access returns 404 (a company in
another tenant is indistinguishable from a missing one — no existence leak).
"""

from __future__ import annotations

import time
import uuid
from typing import Annotated, Literal

from encomm_domain.enums import CompanyStatus, ReconciliationStatus, RiskLevel
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select

from app.api.deps import DbSession, TenantContext, get_tenant_context
from app.models.company import ClientCompany
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.schemas.company import CompanyDetail, CompanyListItem, CompanyListResponse
from app.schemas.digital_twin import DigitalTwinResponse, FinancialSummaryResponse
from app.schemas.reconciliation import (
    ReconcileResponse,
    ReconciliationListResponse,
    ReconciliationResultItem,
    ReconciliationRunSummary,
)
from app.services.digital_twin import _period_range, build_digital_twin, compute_financial_summary
from app.services.reconciliation import run_company_reconciliation

router = APIRouter(prefix="/companies", tags=["companies"])

# Strict sort allowlist — arbitrary SQL sort fields are rejected.
_SORT_COLUMNS = {
    "legal_name": ClientCompany.legal_name,
    "trade_name": ClientCompany.trade_name,
    "tax_id": ClientCompany.tax_id,
    "status": ClientCompany.status,
    "risk_score": ClientCompany.risk_score,
    "created_at": ClientCompany.created_at,
    "updated_at": ClientCompany.updated_at,
}
SortOrder = Literal["asc", "desc"]


async def _get_company_or_404(
    db, tenant: TenantContext, company_id: uuid.UUID
) -> ClientCompany:
    company = await db.scalar(
        select(ClientCompany).where(
            ClientCompany.id == company_id,
            ClientCompany.tenant_id == tenant.tenant_id,
        )
    )
    if company is None:
        raise HTTPException(status_code=404, detail="Η επιχείρηση δεν βρέθηκε.")
    return company


def _escape_like(value: str) -> str:
    """Escape LIKE wildcards so user input is matched literally."""
    return (
        value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )


@router.get("", response_model=CompanyListResponse)
async def list_companies(
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[str | None, Query(max_length=200)] = None,
    status: Annotated[CompanyStatus | None, Query()] = None,
    risk_level: Annotated[RiskLevel | None, Query()] = None,
    sort: Annotated[str, Query()] = "legal_name",
    order: Annotated[SortOrder, Query()] = "asc",
) -> CompanyListResponse:
    if sort not in _SORT_COLUMNS:
        raise HTTPException(
            status_code=400, detail="Μη έγκυρο πεδίο ταξινόμησης."
        )

    conditions = [ClientCompany.tenant_id == tenant.tenant_id]
    if status is not None:
        conditions.append(ClientCompany.status == status)
    if risk_level is not None:
        conditions.append(ClientCompany.risk_level == risk_level)
    if search:
        pattern = f"%{_escape_like(search)}%"
        conditions.append(
            or_(
                ClientCompany.legal_name.ilike(pattern, escape="\\"),
                ClientCompany.trade_name.ilike(pattern, escape="\\"),
                ClientCompany.tax_id.ilike(pattern, escape="\\"),
            )
        )

    total = (
        await db.scalar(
            select(func.count()).select_from(ClientCompany).where(*conditions)
        )
    ) or 0

    column = _SORT_COLUMNS[sort]
    order_by = column.asc() if order == "asc" else column.desc()
    rows = (
        (await db.execute(
            select(ClientCompany)
            .where(*conditions)
            .order_by(order_by)
            .offset(offset)
            .limit(limit)
        ))
        .scalars()
        .all()
    )
    return CompanyListResponse(
        items=[CompanyListItem.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{company_id}", response_model=CompanyDetail)
async def get_company(
    company_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
) -> CompanyDetail:
    company = await _get_company_or_404(db, tenant, company_id)
    return CompanyDetail.model_validate(company)


@router.post("/{company_id}/reconcile", response_model=ReconcileResponse)
async def reconcile_company(
    company_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
) -> ReconcileResponse:
    """Run deterministic reconciliation for one company (synchronous)."""
    await _get_company_or_404(db, tenant, company_id)
    started = time.perf_counter()
    try:
        outcome = await run_company_reconciliation(
            db, tenant_id=tenant.tenant_id, company_id=company_id
        )
    except Exception as exc:  # noqa: BLE001 — Greek user-facing error
        raise HTTPException(
            status_code=500, detail="Η αντιπαραβολή απέτυχε. Δοκιμάστε ξανά."
        ) from exc
    duration = round(time.perf_counter() - started, 3)
    return ReconcileResponse(
        run_id=outcome.run_id,
        status=outcome.status,
        counters=outcome.counters,
        findings_created=outcome.findings_created,
        findings_updated=outcome.findings_updated,
        risk_score=outcome.risk.score,
        risk_level=outcome.risk.level,
        duration=duration,
    )


@router.get("/{company_id}/reconciliation", response_model=ReconciliationListResponse)
async def list_company_reconciliation(
    company_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: Annotated[ReconciliationStatus | None, Query()] = None,
) -> ReconciliationListResponse:
    """Latest run summary + paginated, status-filterable results."""
    await _get_company_or_404(db, tenant, company_id)

    latest_run = (
        await db.scalar(
            select(ReconciliationRun)
            .where(
                ReconciliationRun.tenant_id == tenant.tenant_id,
                ReconciliationRun.company_id == company_id,
            )
            .order_by(ReconciliationRun.completed_at.desc().nulls_last(),
                      ReconciliationRun.started_at.desc())
            .limit(1)
        )
    )

    conditions = [
        ReconciliationResult.tenant_id == tenant.tenant_id,
        ReconciliationResult.company_id == company_id,
    ]
    if latest_run is not None:
        conditions.append(ReconciliationResult.run_id == latest_run.id)
    if status is not None:
        conditions.append(ReconciliationResult.status == status)

    total = (
        await db.scalar(
            select(func.count()).select_from(ReconciliationResult).where(*conditions)
        )
    ) or 0
    rows = (
        await db.execute(
            select(ReconciliationResult)
            .where(*conditions)
            .order_by(ReconciliationResult.id.desc())
            .offset(offset)
            .limit(limit)
        )
    ).scalars().all()

    return ReconciliationListResponse(
        latest_run=(
            ReconciliationRunSummary.model_validate(latest_run)
            if latest_run is not None
            else None
        ),
        items=[ReconciliationResultItem.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{company_id}/digital-twin", response_model=DigitalTwinResponse)
async def get_digital_twin(
    company_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    period: Annotated[str | None, Query(max_length=7)] = None,
) -> DigitalTwinResponse:
    await _get_company_or_404(db, tenant, company_id)
    twin = await build_digital_twin(
        db, tenant_id=tenant.tenant_id, company_id=company_id, period=period
    )
    return DigitalTwinResponse(
        company=twin.company,
        period=twin.period,
        financial_summary=twin.financial_summary,
        reconciliation=twin.reconciliation,
        risk=twin.risk,
        audit_readiness=twin.audit_readiness,
        last_reconciliation_at=twin.last_reconciliation_at,
        data_limitations=twin.data_limitations,
    )


@router.get("/{company_id}/financial-summary", response_model=FinancialSummaryResponse)
async def get_financial_summary(
    company_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    period: Annotated[str | None, Query(max_length=7)] = None,
) -> FinancialSummaryResponse:
    await _get_company_or_404(db, tenant, company_id)
    start, end, label = _period_range(period)
    financials = await compute_financial_summary(
        db, tenant_id=tenant.tenant_id, company_id=company_id, start=start, end=end
    )
    return FinancialSummaryResponse(
        company_id=company_id,
        period={
            "start": start.isoformat() if start else None,
            "end": end.isoformat() if end else None,
            "label": label,
        },
        financial_summary=financials.to_dict(),
    )