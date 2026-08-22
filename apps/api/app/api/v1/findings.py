"""Findings API (blueprint §21 Findings) — tenant-scoped, filterable."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from encomm_domain.enums import FindingSeverity, FindingStatus
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select

from app.api.deps import DbSession, TenantContext, get_tenant_context
from app.models.finding import Finding
from app.models.rule import Rule
from app.schemas.findings import FindingItem, FindingListResponse

router = APIRouter(prefix="/findings", tags=["findings"])

# Strict sort allowlist — arbitrary SQL sort fields are rejected.
_SORT_COLUMNS = {
    "detected_at": Finding.detected_at,
    "severity": Finding.severity,
    "title": Finding.title,
    "created_at": Finding.created_at,
}
SortOrder = Literal["asc", "desc"]


def _finding_identity(row) -> dict:
    """Join Finding with its Rule to surface rule_code/version."""
    finding, code, version = row
    return {
        "id": finding.id,
        "company_id": finding.company_id,
        "rule_code": code,
        "rule_version": version,
        "type": finding.type,
        "severity": finding.severity,
        "title": finding.title,
        "description": finding.description,
        "evidence": finding.evidence,
        "confidence": finding.confidence,
        "status": finding.status,
        "assigned_to": finding.assigned_to,
        "fingerprint": finding.fingerprint,
        "detected_at": finding.detected_at,
        "reviewed_at": finding.reviewed_at,
        "resolved_at": finding.resolved_at,
    }


@router.get("", response_model=FindingListResponse)
async def list_findings(
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    company_id: Annotated[uuid.UUID | None, Query()] = None,
    severity: Annotated[FindingSeverity | None, Query()] = None,
    status: Annotated[FindingStatus | None, Query()] = None,
    rule_code: Annotated[str | None, Query(max_length=20)] = None,
    sort: Annotated[str, Query()] = "detected_at",
    order: Annotated[SortOrder, Query()] = "desc",
) -> FindingListResponse:
    if sort not in _SORT_COLUMNS:
        raise HTTPException(status_code=400, detail="Μη έγκυρο πεδίο ταξινόμησης ευρημάτων.")

    conditions = [Finding.tenant_id == tenant.tenant_id]
    if company_id is not None:
        conditions.append(Finding.company_id == company_id)
    if severity is not None:
        conditions.append(Finding.severity == severity)
    if status is not None:
        conditions.append(Finding.status == status)

    count_stmt = (
        select(func.count())
        .select_from(Finding)
        .join(Rule, Rule.id == Finding.rule_id)
        .where(*conditions)
    )
    if rule_code:
        count_stmt = count_stmt.where(Rule.code == rule_code)
    total = (await db.scalar(count_stmt)) or 0

    column = _SORT_COLUMNS[sort]
    order_by = column.asc() if order == "asc" else column.desc()
    stmt = (
        select(Finding, Rule.code, Rule.version)
        .join(Rule, Rule.id == Finding.rule_id)
        .where(*conditions)
        .order_by(order_by, Finding.id.desc())
        .offset(offset)
        .limit(limit)
    )
    if rule_code:
        stmt = stmt.where(Rule.code == rule_code)

    rows = (await db.execute(stmt)).all()
    items = [_finding_identity(row) for row in rows]
    return FindingListResponse(
        items=[FindingItem(**item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{finding_id}", response_model=FindingItem)
async def get_finding(
    finding_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
) -> FindingItem:
    row = (
        await db.execute(
            select(Finding, Rule.code, Rule.version)
            .join(Rule, Rule.id == Finding.rule_id)
            .where(Finding.id == finding_id, Finding.tenant_id == tenant.tenant_id)
        )
    ).first()
    if row is None:
        # 404 for both "missing" and "exists in another tenant".
        raise HTTPException(status_code=404, detail="Το εύρημα δεν βρέθηκε.")
    return FindingItem(**_finding_identity(row))