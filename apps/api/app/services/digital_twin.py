"""Computed Digital Twin (blueprint §8, Phase 3A Part F).

The DigitalTwin is a computed aggregation over normalized data + latest engine
state — deliberately NOT a giant isolated DigitalTwin table. Financial totals
use documented demo mappings (transaction_type labels); nothing here is a tax
conclusion. Audit Readiness stays unavailable (NULL) until the Pre-Audit engine
exists; document-completeness is never invented.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from encomm_domain.enums import FindingSeverity
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import ClientCompany
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.reconciliation import ReconciliationRun
from app.models.risk import RiskEvent
from app.models.transaction import AccountingTransaction

# Documented demo mappings (blueprint §8 financials). "Επιστροφή" (returns) is
# deliberately shown separately because its accounting direction is ambiguous —
# it is never silently folded into revenue or expenses.
REVENUE_TYPES = ("Πώληση",)
EXPENSE_TYPES = ("Αγορά",)
RETURN_TYPES = ("Επιστροφή",)


DATA_LIMITATIONS = [
    (
        "Συνθετικά δεδομένα επίδειξης — τα σύνολα είναι αναλυτικά, "
        "όχι φορολογικά συμπεράσματα."
    ),
    (
        "Ο έλεγχος εγγράφων (Document engine) δεν έχει υλοποιηθεί· "
        "η πληρότητα εγγράφων δεν υπολογίζεται."
    ),
    (
        "Η Ετοιμότητα Ελέγχου (Pre-Audit) δεν έχει υλοποιηθεί· "
        "ο δείκτης παραμένει μη διαθέσιμος."
    ),
    (
        "Ο Δείκτης Προσοχής αντικατοπτρίζει την ανθρώπινη προσοχή "
        "που χρειάζεται ο φάκελος, όχι παράβαση."
    ),
]


@dataclass
class FinancialSummary:
    revenue: Decimal
    expenses: Decimal
    returns: Decimal
    vat_output: Decimal
    vat_input: Decimal
    invoice_count: int
    transaction_count: int

    def to_dict(self) -> dict[str, object]:
        # Decimals are serialized as exact strings with firmly TWO decimal
        # places — "0.00" for zero, negatives included — the frontend parses
        # and formats them with the Greek locale (never floats, never bare
        # "0").
        return {
            "revenue": f"{self.revenue:.2f}",
            "expenses": f"{self.expenses:.2f}",
            "returns": f"{self.returns:.2f}",
            "vat_output": f"{self.vat_output:.2f}",
            "vat_input": f"{self.vat_input:.2f}",
            "invoice_count": self.invoice_count,
            "transaction_count": self.transaction_count,
        }


@dataclass
class DigitalTwinData:
    """Full computed twin payload (company identity + period + aggregates)."""

    company: dict[str, object]
    period: dict[str, object]
    financial_summary: dict[str, object]
    reconciliation: dict[str, object]
    risk: dict[str, object]
    audit_readiness: dict[str, object]
    last_reconciliation_at: object | None
    data_limitations: list[str] = field(default_factory=lambda: list(DATA_LIMITATIONS))


def _period_range(period: str | None) -> tuple[date | None, date | None, str]:
    """Return (start, end, label) for a 'YYYY-MM' period, or None range = all."""
    if period:
        year, sep, month = period.partition("-")
        if sep and year.isdigit() and month.isdigit():
            month_int = int(month)
            end = (
                date(int(year), int(month), 28)
                if month_int == 2
                else _month_end(int(year), month_int)
            )
            return (date(int(year), month_int, 1), end, period)
    return None, None, "all"


def _month_end(year: int, month: int) -> date:
    import calendar

    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, last_day)


async def compute_financial_summary(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    company_id: uuid.UUID,
    start: date | None,
    end: date | None,
) -> FinancialSummary:
    trx_stmt = select(AccountingTransaction).where(
        AccountingTransaction.tenant_id == tenant_id,
        AccountingTransaction.company_id == company_id,
    )
    if start is not None:
        trx_stmt = trx_stmt.where(AccountingTransaction.transaction_date >= _dt_start(start))
        trx_stmt = trx_stmt.where(
            AccountingTransaction.transaction_date <= _dt_end(end)
        )

    revenue = expenses = returns = vat_out = vat_in = Decimal("0")
    trx_count = 0
    for tx in (await db.execute(trx_stmt)).scalars().all():
        trx_count += 1
        kind = (tx.transaction_type or "").strip()
        if kind in REVENUE_TYPES:
            revenue += tx.amount
            vat_out += tx.vat_amount or Decimal("0")
        elif kind in EXPENSE_TYPES:
            expenses += tx.amount
            vat_in += tx.vat_amount or Decimal("0")
        elif kind in RETURN_TYPES:
            returns += tx.amount

    inv_stmt = select(func.count()).select_from(Invoice).where(
        Invoice.tenant_id == tenant_id,
        Invoice.company_id == company_id,
    )
    if start is not None:
        inv_stmt = inv_stmt.where(Invoice.issue_date >= start)
        inv_stmt = inv_stmt.where(Invoice.issue_date <= end)
    invoice_count = (await db.scalar(inv_stmt)) or 0

    return FinancialSummary(
        revenue=revenue,
        expenses=expenses,
        returns=returns,
        vat_output=vat_out,
        vat_input=vat_in,
        invoice_count=invoice_count,
        transaction_count=trx_count,
    )


def _dt_start(d: date):
    from datetime import UTC, datetime

    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def _dt_end(d: date):
    from datetime import UTC, datetime, timedelta

    if d is None:
        return datetime.max.replace(tzinfo=UTC)
    return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=UTC) + timedelta(microseconds=0)


async def build_digital_twin(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    company_id: uuid.UUID,
    period: str | None = None,
) -> DigitalTwinData:
    company = await db.get(ClientCompany, company_id)
    if company is None or company.tenant_id != tenant_id:
        raise ValueError("company not found in tenant")

    start, end, label = _period_range(period)
    financials = await compute_financial_summary(
        db, tenant_id=tenant_id, company_id=company_id, start=start, end=end
    )

    # ---- latest reconciliation run + result counters ----
    latest_run = (
        await db.scalar(
            select(ReconciliationRun)
            .where(
                ReconciliationRun.tenant_id == tenant_id,
                ReconciliationRun.company_id == company_id,
                ReconciliationRun.status == "completed",
            )
            .order_by(ReconciliationRun.completed_at.desc(), ReconciliationRun.id.desc())
        )
    )
    reconciliation: dict[str, object] = {"latest_run_id": None, "counters": {}}
    last_reconciliation_at = None
    if latest_run is not None:
        reconciliation = {
            "latest_run_id": latest_run.id,
            "run_status": latest_run.status.value,
            "total_erp_records": latest_run.total_erp_records,
            "total_mydata_records": latest_run.total_mydata_records,
            "rule_pack_version": latest_run.rule_pack_version,
            "counters": latest_run.counters or {},
        }
        last_reconciliation_at = latest_run.completed_at or latest_run.started_at

    # ---- active findings by severity + latest risk components ----
    sev_rows = (
        await db.execute(
            select(Finding.severity, func.count())
            .where(
                Finding.tenant_id == tenant_id,
                Finding.company_id == company_id,
                Finding.status.in_(["open", "reviewed"]),
            )
            .group_by(Finding.severity)
        )
    ).all()
    open_by_severity: dict[str, int] = {s.value: 0 for s in FindingSeverity}
    for severity, count in sev_rows:
        open_by_severity[severity.value] = count

    latest_event = (
        await db.scalar(
            select(RiskEvent)
            .where(
                RiskEvent.tenant_id == tenant_id,
                RiskEvent.company_id == company_id,
            )
            .order_by(RiskEvent.detected_at.desc(), RiskEvent.id.desc())
        )
    )
    risk = {
        "score": company.risk_score,
        "level": company.risk_level.value,
        "components": latest_event.payload if latest_event is not None else None,
        "open_findings_by_severity": open_by_severity,
        "open_findings_total": sum(open_by_severity.values()),
    }

    return DigitalTwinData(
        company={
            "id": company.id,
            "legal_name": company.legal_name,
            "trade_name": company.trade_name,
            "tax_id": company.tax_id,
            "legal_form": company.legal_form,
            "status": company.status.value,
            "external_id": company.external_id,
        },
        period={"start": start.isoformat() if start else None,
                "end": end.isoformat() if end else None, "label": label},
        financial_summary=financials.to_dict(),
        reconciliation=reconciliation,
        risk=risk,
        audit_readiness={
            "score": None,
            "status": "unavailable",
            "message": "Δεν έχει υπολογιστεί ακόμη",
        },
        last_reconciliation_at=last_reconciliation_at,
    )