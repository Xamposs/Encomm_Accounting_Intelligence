"""Reconciliation orchestration (Phase 3A Part C).

- One `ReconciliationRun` + N `ReconciliationResult` rows per company run.
- Deterministic matching (app.services.reconciliation.engine).
- Idempotent finding creation / stale resolution (findings.py).
- Deterministic risk recomputation after every run (risk.py).
- Atomic per company: everything for one company commits or rolls back
  together; a failure persists a FAILED run row with a sanitized error summary
  (raw invoice/myDATA payloads are never logged or persisted in errors).
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from encomm_domain.conventions import utc_now
from encomm_domain.enums import ReconciliationRunStatus, ReconciliationStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.rule import Rule
from app.rules import RULE_PACK_VERSION, ensure_rules, resolver_defaults

from .engine import ErpRow, MatchDecision, MyDataRow, build_decisions
from .findings import build_finding_specs, sync_findings
from .risk import RiskOutcome, apply_risk

# Result statuses that a run can count (all of ReconciliationStatus).
_COUNTER_KEYS = [status.value for status in ReconciliationStatus]


@dataclass(frozen=True)
class ReconciliationCache:
    """Tenant-wide lightweight rows + rule pack, loaded once and reused."""

    erp_rows: list[ErpRow]
    mydata_rows: list[MyDataRow]
    rule_ids: dict[str, uuid.UUID]
    amount_tolerance: Decimal
    vat_tolerance: Decimal
    rule_pack_version: str = RULE_PACK_VERSION


@dataclass
class RunOutcome:
    run_id: uuid.UUID
    company_id: uuid.UUID
    status: ReconciliationRunStatus
    counters: dict[str, int]
    findings_created: int
    findings_updated: int
    risk: RiskOutcome
    total_erp_records: int
    total_mydata_records: int


async def load_reconciliation_cache(
    db: AsyncSession, *, tenant_id: uuid.UUID
) -> ReconciliationCache:
    """Load tenant-wide projections + rule pack once for a tenant-wide run."""
    rule_ids = await ensure_rules(db)
    rules = {
        rule.code: rule
        for rule in (
            await db.scalars(
                select(Rule).where(Rule.code.in_(["RECON-003", "VAT-002"]))
            )
        ).all()
    }
    tolerances = resolver_defaults(
        rules.get("RECON-003").config if rules.get("RECON-003") else None
    )
    vat_tolerances = resolver_defaults(
        rules.get("VAT-002").config if rules.get("VAT-002") else None
    )
    return ReconciliationCache(
        erp_rows=await _load_erp_rows(db, tenant_id),
        mydata_rows=await _load_mydata_rows(db, tenant_id),
        rule_ids=rule_ids,
        amount_tolerance=tolerances["amount_tolerance"],
        vat_tolerance=vat_tolerances["vat_tolerance"],
    )


async def run_company_reconciliation(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    company_id: uuid.UUID,
    cache: ReconciliationCache | None = None,
) -> RunOutcome:
    """Reconcile ONE company atomically; commits on success, persists a FAILED
    run row on failure and re-raises."""
    started = utc_now()
    if cache is None:
        cache = await load_reconciliation_cache(db, tenant_id=tenant_id)

    decisions = build_decisions(
        company_id,
        cache.erp_rows,
        cache.mydata_rows,
        amount_tolerance=cache.amount_tolerance,
        vat_tolerance=cache.vat_tolerance,
    )
    company_erp = [r for r in cache.erp_rows if r.company_id == company_id]
    company_mydata = [r for r in cache.mydata_rows if r.company_id == company_id]

    run = ReconciliationRun(
        tenant_id=tenant_id,
        company_id=company_id,
        status=ReconciliationRunStatus.RUNNING,
        started_at=started,
        rule_pack_version=cache.rule_pack_version,
        total_erp_records=len(company_erp),
        total_mydata_records=len(company_mydata),
        counters={key: 0 for key in _COUNTER_KEYS},
    )
    db.add(run)
    await db.flush()  # materialize run.id

    try:
        counters = _counters(decisions)
        run.counters = counters
        for decision in decisions:
            db.add(_result_row(tenant_id, run.id, decision))

        specs = build_finding_specs(tenant_id, decisions)
        created, updated = await sync_findings(
            db,
            tenant_id=tenant_id,
            company_id=company_id,
            specs=specs,
            rule_ids=cache.rule_ids,
            detected_at=started,
        )
        risk = await apply_risk(
            db, tenant_id=tenant_id, company_id=company_id, detected_at=started
        )

        run.status = ReconciliationRunStatus.COMPLETED
        run.completed_at = utc_now()
        await db.commit()
        return RunOutcome(
            run_id=run.id,
            company_id=company_id,
            status=run.status,
            counters=counters,
            findings_created=created,
            findings_updated=updated,
            risk=risk,
            total_erp_records=len(company_erp),
            total_mydata_records=len(company_mydata),
        )
    except Exception as exc:  # noqa: BLE001 — clean rollback + FAILED run row
        await db.rollback()
        failed = ReconciliationRun(
            tenant_id=tenant_id,
            company_id=company_id,
            status=ReconciliationRunStatus.FAILED,
            started_at=started,
            completed_at=utc_now(),
            rule_pack_version=cache.rule_pack_version,
            total_erp_records=len(company_erp),
            total_mydata_records=len(company_mydata),
            error_summary=_safe_error(exc),
        )
        db.add(failed)
        await db.commit()
        raise


async def _load_erp_rows(db: AsyncSession, tenant_id: uuid.UUID) -> list[ErpRow]:
    stmt = select(
        Invoice.id,
        Invoice.company_id,
        Invoice.mark,
        Invoice.uid,
        Invoice.issuer_tax_id,
        Invoice.receiver_tax_id,
        Invoice.issue_date,
        Invoice.net_amount,
        Invoice.vat_amount,
        Invoice.gross_amount,
        Invoice.classification_code,
        Invoice.source_external_id,
        Invoice.created_at,
    ).where(Invoice.tenant_id == tenant_id)
    return [
        ErpRow(
            id=row[0], company_id=row[1], mark=row[2], uid=row[3],
            issuer_tax_id=row[4], receiver_tax_id=row[5], issue_date=row[6],
            net_amount=row[7], vat_amount=row[8], gross_amount=row[9],
            classification_code=row[10], source_external_id=row[11],
            created_at=row[12] or datetime.now(UTC),
        )
        for row in (await db.execute(stmt)).all()
    ]


async def _load_mydata_rows(db: AsyncSession, tenant_id: uuid.UUID) -> list[MyDataRow]:
    stmt = select(
        MyDataRecord.id,
        MyDataRecord.company_id,
        MyDataRecord.mark,
        MyDataRecord.uid,
        MyDataRecord.issuer_tax_id,
        MyDataRecord.receiver_tax_id,
        MyDataRecord.issue_date,
        MyDataRecord.net_amount,
        MyDataRecord.vat_amount,
        MyDataRecord.gross_amount,
        MyDataRecord.classification,
        MyDataRecord.fetched_at,
    ).where(MyDataRecord.tenant_id == tenant_id)
    return [
        MyDataRow(
            id=row[0], company_id=row[1], mark=row[2], uid=row[3],
            issuer_tax_id=row[4], receiver_tax_id=row[5], issue_date=row[6],
            net_amount=row[7], vat_amount=row[8], gross_amount=row[9],
            classification=row[10], fetched_at=row[11],
        )
        for row in (await db.execute(stmt)).all()
    ]


def _counters(decisions: list[MatchDecision]) -> dict[str, int]:
    counts = Counter(decision.status.value for decision in decisions)
    return {key: counts.get(key, 0) for key in _COUNTER_KEYS}


def _result_row(
    tenant_id: uuid.UUID, run_id: uuid.UUID, decision: MatchDecision
) -> ReconciliationResult:
    return ReconciliationResult(
        tenant_id=tenant_id,
        company_id=decision.company_id,
        run_id=run_id,
        invoice_id=decision.invoice_id,
        mydata_record_id=decision.mydata_record_id,
        status=decision.status,
        match_method=decision.match_method,
        confidence=decision.confidence,
        amount_difference=decision.amount_difference,
        vat_difference=decision.vat_difference,
        evidence=decision.evidence,
    )


def _safe_error(exc: BaseException) -> dict[str, Any]:
    """Sanitized error summary — exception type + truncated message only, never
    payloads, never identifiers beyond the message itself."""
    return {
        "error_type": type(exc).__name__,
        "message": str(exc)[:200],
    }