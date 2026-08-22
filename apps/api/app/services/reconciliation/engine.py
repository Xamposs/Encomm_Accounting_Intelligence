"""Deterministic ERP ↔ myDATA matching core (blueprint §11, Phase 3A).

Pure functions — no database access, no I/O. The engine loads whole-tenant
lightweight rows once (O(N) memory for the 20k/20k demo), builds dictionary
indexes (no O(n²) scanning), and produces one `MatchDecision` per ERP invoice
plus one per unmatched myDATA record.

Matching precedence per ERP invoice (blueprint §11):
  1. exact MARK (tenant-wide; duplicate MARK groups are resolved first),
  2. exact UID when MARK is unavailable,
  3. strict composite fallback (tax IDs, date, net, VAT, gross) when neither
     key exists — restricted to the ERP invoice's OWN company,
  4. ambiguous candidates → `manual_review` (never guessed),
  5. otherwise `missing_in_mydata`.

Cross-company ownership safety (Phase 3A):
  - a unique MARK or UID whose ERP row and myDATA record belong to DIFFERENT
    companies inside the same tenant is an unresolved ownership conflict →
    `manual_review` with grounded evidence (never a silent matched pair),
  - the strict composite fallback only considers myDATA records of the SAME
    company as the ERP invoice — an all-fields-equal record of another company
    is a data mix-up, not a match,
  - tenant isolation is enforced one level up: the service passes only THIS
    tenant's rows into the engine, so MARK/UID values can never match across
    tenants.

Duplicate MARK handling (tenant-wide, per the known generator behaviour):
  - a MARK with >1 ERP rows anywhere in the tenant forms a duplicate group,
  - one canonical ERP invoice is picked deterministically (amount-consistent
    with the myDATA record, then same company, then earliest row),
  - only the ADDITIONAL rows are marked `duplicate_suspected`; the canonical
    row proceeds to normal matching and is never double-counted.

All money compares use Decimal with explicit, versioned tolerances.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from encomm_domain.enums import ReconciliationStatus

# Match methods recorded on results (config-driven; documented in README).
MARK_EXACT = "mark_exact"
UID_EXACT = "uid_exact"
COMPOSITE = "composite"

_ONE = Decimal("1.0")
_EIGHTY = Decimal("0.8")


@dataclass(frozen=True)
class ErpRow:
    """Lightweight ERP invoice projection used by the matcher."""

    id: uuid.UUID
    company_id: uuid.UUID
    mark: str | None
    uid: str | None
    issuer_tax_id: str
    receiver_tax_id: str
    issue_date: date
    net_amount: Decimal
    vat_amount: Decimal
    gross_amount: Decimal
    classification_code: str | None
    source_external_id: str | None
    created_at: datetime


@dataclass(frozen=True)
class MyDataRow:
    """Lightweight myDATA record projection used by the matcher."""

    id: uuid.UUID
    company_id: uuid.UUID
    mark: str | None
    uid: str | None
    issuer_tax_id: str
    receiver_tax_id: str
    issue_date: date
    net_amount: Decimal
    vat_amount: Decimal
    gross_amount: Decimal
    classification: str | None
    fetched_at: datetime | None


@dataclass(frozen=True)
class MatchDecision:
    """One deterministic reconciliation outcome (result row payload)."""

    status: ReconciliationStatus
    company_id: uuid.UUID
    invoice_id: uuid.UUID | None = None
    mydata_record_id: uuid.UUID | None = None
    match_method: str | None = None
    confidence: Decimal = _ONE
    amount_difference: Decimal | None = None
    vat_difference: Decimal | None = None
    evidence: dict[str, Any] = field(default_factory=dict)


def _row_sort_key(row: ErpRow | MyDataRow):
    """Deterministic total order: issue date, then created_at, then id."""
    return (row.issue_date, getattr(row, "created_at", datetime.min), str(row.id))


def build_decisions(
    company_id: uuid.UUID,
    erp_rows: list[ErpRow],
    mydata_rows: list[MyDataRow],
    *,
    amount_tolerance: Decimal = Decimal("0.00"),
    vat_tolerance: Decimal = Decimal("0.00"),
) -> list[MatchDecision]:
    """Produce every reconciliation decision for ONE company.

    `erp_rows` / `mydata_rows` are the tenant-wide lightweight rows; only rows
    belonging to `company_id` are classified. Deterministic for equal inputs.
    """
    # ----------------------------------------------------------- tenant indexes
    erp_by_mark: dict[str, list[ErpRow]] = {}
    for row in erp_rows:
        if row.mark:
            erp_by_mark.setdefault(row.mark, []).append(row)
    mydata_by_mark: dict[str, MyDataRow] = {}
    mydata_by_uid: dict[str, list[MyDataRow]] = {}
    for row in mydata_rows:
        if row.mark:
            mydata_by_mark[row.mark] = row  # unique per tenant (DB constraint)
        if row.uid:
            mydata_by_uid.setdefault(row.uid, []).append(row)

    # MARKs appearing in >1 ERP rows anywhere in the tenant.
    duplicate_marks = {m for m, rows in erp_by_mark.items() if len(rows) > 1}

    company_erp = sorted(
        (r for r in erp_rows if r.company_id == company_id), key=_row_sort_key
    )
    company_mydata = sorted(
        (r for r in mydata_rows if r.company_id == company_id), key=_row_sort_key
    )

    decisions: list[MatchDecision] = []
    matched_mydata_ids: set[uuid.UUID] = set()

    for inv in company_erp:
        mark = inv.mark or ""

        # -------- duplicate precedence (tenant-wide MARK group) --------
        if mark and mark in duplicate_marks:
            group = erp_by_mark[mark]
            canonical = _pick_canonical(
                group,
                mydata_by_mark.get(mark),
                amount_tolerance=amount_tolerance,
                vat_tolerance=vat_tolerance,
            )
            if inv.id != canonical.id:
                decisions.append(
                    MatchDecision(
                        status=ReconciliationStatus.DUPLICATE_SUSPECTED,
                        company_id=company_id,
                        invoice_id=inv.id,
                        match_method=MARK_EXACT,
                        confidence=_ONE,
                        evidence={
                            "mark": mark,
                            "duplicate_invoice_id": str(inv.id),
                            "canonical_invoice_id": str(canonical.id),
                            "group_size": len(group),
                        },
                    )
                )
                continue
            # canonical row continues to normal matching below.

        my: MyDataRow | None = None
        method: str | None = None

        # -------- 1) exact MARK --------
        if mark:
            my = mydata_by_mark.get(mark)
            if my is not None and my.company_id != inv.company_id:
                # Ownership conflict: the unique MARK exists but is owned by
                # a DIFFERENT company of the same tenant. Never a silent
                # matched pair — the accountant decides.
                decisions.append(
                    MatchDecision(
                        status=ReconciliationStatus.MANUAL_REVIEW,
                        company_id=company_id,
                        invoice_id=inv.id,
                        mydata_record_id=my.id,
                        match_method=MARK_EXACT,
                        confidence=_EIGHTY,
                        evidence={
                            "mark": mark,
                            "invoice_id": str(inv.id),
                            "mydata_record_id": str(my.id),
                            "erp_company_id": str(inv.company_id),
                            "mydata_company_id": str(my.company_id),
                            "reason": (
                                "Το ίδιο MARK ανήκει σε διαφορετική επιχείρηση "
                                "εντός του ενοικιαστή — εκκρεμεί έλεγχος ιδιοκτησίας."
                            ),
                        },
                    )
                )
                continue
            if my is not None:
                method = MARK_EXACT

        # -------- 2) exact UID when MARK is unavailable --------
        if my is None and inv.uid:
            candidates = mydata_by_uid.get(inv.uid, [])
            if len(candidates) == 1:
                candidate = candidates[0]
                if candidate.company_id != inv.company_id:
                    decisions.append(
                        MatchDecision(
                            status=ReconciliationStatus.MANUAL_REVIEW,
                            company_id=company_id,
                            invoice_id=inv.id,
                            mydata_record_id=candidate.id,
                            match_method=UID_EXACT,
                            confidence=_EIGHTY,
                            evidence={
                                "uid": inv.uid,
                                "invoice_id": str(inv.id),
                                "mydata_record_id": str(candidate.id),
                                "erp_company_id": str(inv.company_id),
                                "mydata_company_id": str(candidate.company_id),
                                "reason": (
                                    "Το ίδιο UID ανήκει σε διαφορετική επιχείρηση "
                                    "εντός του ενοικιαστή — εκκρεμεί έλεγχος ιδιοκτησίας."
                                ),
                            },
                        )
                    )
                    continue
                my = candidate
                method = UID_EXACT
            elif len(candidates) > 1:
                # ambiguity — never guess; the accountant decides.
                decisions.append(
                    MatchDecision(
                        status=ReconciliationStatus.MANUAL_REVIEW,
                        company_id=company_id,
                        invoice_id=inv.id,
                        match_method=UID_EXACT,
                        confidence=_EIGHTY,
                        evidence={
                            "uid": inv.uid,
                            "candidate_mydata_ids": [str(c.id) for c in candidates],
                        },
                    )
                )
                continue

        # -------- 3) strict composite fallback (no MARK, no UID) --------
        if my is None and not mark and not inv.uid:
            candidates = _composite_candidates(
                inv,
                [m for m in mydata_rows if m.id not in matched_mydata_ids],
                amount_tolerance=amount_tolerance,
                vat_tolerance=vat_tolerance,
            )
            if len(candidates) == 1:
                my = candidates[0]
                method = COMPOSITE
            elif len(candidates) > 1:
                decisions.append(
                    MatchDecision(
                        status=ReconciliationStatus.MANUAL_REVIEW,
                        company_id=company_id,
                        invoice_id=inv.id,
                        match_method=COMPOSITE,
                        confidence=_EIGHTY,
                        evidence={
                            "candidate_mydata_ids": [str(c.id) for c in candidates],
                        },
                    )
                )
                continue

        if my is None:
            decisions.append(
                MatchDecision(
                    status=ReconciliationStatus.MISSING_IN_MYDATA,
                    company_id=company_id,
                    invoice_id=inv.id,
                    match_method=None,
                    confidence=_ONE,
                    evidence={"invoice_id": str(inv.id), "mark": mark, "uid": inv.uid or ""},
                )
            )
            continue

        matched_mydata_ids.add(my.id)
        decisions.append(
            _classify_pair(
                inv,
                my,
                method or MARK_EXACT,
                amount_tolerance=amount_tolerance,
                vat_tolerance=vat_tolerance,
            )
        )

    # -------- unmatched myDATA records -> missing_in_erp --------
    for my in company_mydata:
        if my.id in matched_mydata_ids:
            continue
        decisions.append(
            MatchDecision(
                status=ReconciliationStatus.MISSING_IN_ERP,
                company_id=company_id,
                mydata_record_id=my.id,
                match_method=None,
                confidence=_ONE,
                evidence={
                    "mydata_record_id": str(my.id),
                    "mark": my.mark or "",
                    "uid": my.uid or "",
                },
            )
        )

    return decisions


def _pick_canonical(
    group: list[ErpRow],
    mydata: MyDataRow | None,
    *,
    amount_tolerance: Decimal,
    vat_tolerance: Decimal,
) -> ErpRow:
    """Deterministic canonical selection inside a duplicate MARK group.

    Priority:
      1. rows whose net/VAT amounts agree with the shared myDATA record — the
         row that actually produced the record (duplicate re-issues carry
         arbitrary values; the generator re-issues foreign marks),
      2. rows owned by the same company as the myDATA record,
      3. the earliest row (issue_date, created_at, id).

    Rule 1 is what keeps the known synthetic duplicate groups exact: the
    canonical (matched) row is always the value-consistent one and every
    ADDITIONAL row is `duplicate_suspected` — never a silent amount mismatch
    or a double count.
    """
    if mydata is not None:
        consistent = [
            r
            for r in group
            if abs(r.net_amount - mydata.net_amount) <= amount_tolerance
            and abs(r.vat_amount - mydata.vat_amount) <= vat_tolerance
        ]
        if consistent:
            return min(consistent, key=_row_sort_key)
        same_company = [r for r in group if r.company_id == mydata.company_id]
        if same_company:
            return min(same_company, key=_row_sort_key)
    return min(group, key=_row_sort_key)


def _composite_candidates(
    inv: ErpRow,
    mydata_rows: list[MyDataRow],
    *,
    amount_tolerance: Decimal,
    vat_tolerance: Decimal,
) -> list[MyDataRow]:
    """Strict composite fallback: tax IDs (either direction), same issue date,
    net/VAT/gross within tolerance. Reference is used when the record carries
    one (myDATA rows carry none in the current schema).

    Only myDATA rows belonging to the ERP invoice's OWN company are eligible:
    an all-fields-equal record of a different company is an ownership
    conflict (data mix-up), never a silent same-tenant match.
    """
    candidates: list[MyDataRow] = []
    for my in mydata_rows:
        if my.company_id != inv.company_id:
            continue
        if _tax_pair(inv, my) is False:
            continue
        if my.issue_date != inv.issue_date:
            continue
        if abs(my.net_amount - inv.net_amount) > amount_tolerance:
            continue
        if abs(my.vat_amount - inv.vat_amount) > vat_tolerance:
            continue
        if abs(my.gross_amount - inv.gross_amount) > amount_tolerance + vat_tolerance:
            continue
        candidates.append(my)
    return candidates


def _tax_pair(inv: ErpRow, my: MyDataRow) -> bool:
    forward = (
        inv.issuer_tax_id == my.issuer_tax_id and inv.receiver_tax_id == my.receiver_tax_id
    )
    reverse = (
        inv.issuer_tax_id == my.receiver_tax_id and inv.receiver_tax_id == my.issuer_tax_id
    )
    return forward or reverse


def _classify_pair(
    inv: ErpRow,
    my: MyDataRow,
    method: str,
    *,
    amount_tolerance: Decimal,
    vat_tolerance: Decimal,
) -> MatchDecision:
    """Amount → VAT → classification check priority (mirrors the generator's
    recount logic, so the six intentional categories never double-count)."""
    amount_difference = inv.net_amount - my.net_amount
    vat_difference = inv.vat_amount - my.vat_amount
    base_evidence = {
        "invoice_id": str(inv.id),
        "mydata_record_id": str(my.id),
        "mark": inv.mark or "",
        "match_method": method,
    }

    if abs(amount_difference) > amount_tolerance:
        return MatchDecision(
            status=ReconciliationStatus.AMOUNT_MISMATCH,
            company_id=inv.company_id,
            invoice_id=inv.id,
            mydata_record_id=my.id,
            match_method=method,
            confidence=_ONE if method != COMPOSITE else _EIGHTY,
            amount_difference=amount_difference,
            evidence={
                **base_evidence,
                "net_amount_erp": str(inv.net_amount),
                "net_amount_mydata": str(my.net_amount),
            },
        )

    if abs(vat_difference) > vat_tolerance:
        return MatchDecision(
            status=ReconciliationStatus.VAT_MISMATCH,
            company_id=inv.company_id,
            invoice_id=inv.id,
            mydata_record_id=my.id,
            match_method=method,
            confidence=_ONE if method != COMPOSITE else _EIGHTY,
            vat_difference=vat_difference,
            evidence={
                **base_evidence,
                "vat_amount_erp": str(inv.vat_amount),
                "vat_amount_mydata": str(my.vat_amount),
            },
        )

    if (inv.classification_code or "") != (my.classification or ""):
        return MatchDecision(
            status=ReconciliationStatus.CLASSIFICATION_MISMATCH,
            company_id=inv.company_id,
            invoice_id=inv.id,
            mydata_record_id=my.id,
            match_method=method,
            confidence=_ONE if method != COMPOSITE else _EIGHTY,
            evidence={
                **base_evidence,
                "classification_erp": inv.classification_code or "",
                "classification_mydata": my.classification or "",
            },
        )

    return MatchDecision(
        status=ReconciliationStatus.MATCHED,
        company_id=inv.company_id,
        invoice_id=inv.id,
        mydata_record_id=my.id,
        match_method=method,
        confidence=_ONE if method != COMPOSITE else _EIGHTY,
        evidence=base_evidence,
    )