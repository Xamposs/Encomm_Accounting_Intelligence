"""Pure reconciliation matching tests (Phase 3A Part H)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from app.services.reconciliation.engine import (
    COMPOSITE,
    MARK_EXACT,
    UID_EXACT,
    ErpRow,
    MyDataRow,
    build_decisions,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _uid(i: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_OID, f"test-{i}"))


def mk_erp(*, mark=None, uid=None, company=None, net="100.00", vat="24.00",
           cls="301", issuer="111", receiver="222", issue_date=date(2026, 1, 15),
           gross=None) -> ErpRow:
    gross = gross if gross is not None else str(Decimal(net) + Decimal(vat))
    return ErpRow(
        id=uuid.uuid4(), company_id=company or COMPANY_A, mark=mark, uid=uid,
        issuer_tax_id=issuer, receiver_tax_id=receiver, issue_date=issue_date,
        net_amount=Decimal(net), vat_amount=Decimal(vat), gross_amount=Decimal(gross),
        classification_code=cls, source_external_id=None, created_at=NOW,
    )


def mk_my(*, mark=None, uid=None, company=None, net="100.00", vat="24.00",
          cls="301", issuer="111", receiver="222", issue_date=date(2026, 1, 15),
          gross=None) -> MyDataRow:
    gross = gross if gross is not None else str(Decimal(net) + Decimal(vat))
    return MyDataRow(
        id=uuid.uuid4(), company_id=company or COMPANY_A, mark=mark, uid=uid,
        issuer_tax_id=issuer, receiver_tax_id=receiver, issue_date=issue_date,
        net_amount=Decimal(net), vat_amount=Decimal(vat), gross_amount=Decimal(gross),
        classification=cls, fetched_at=None,
    )


COMPANY_A = uuid.uuid4()
COMPANY_B = uuid.uuid4()
COMPANY_C = uuid.uuid4()

M = "2000000000000001"  # a MARK


def decisions_for(company, erp_rows, my_rows, **tol):
    return {
        d.status.value: d for d in build_decisions(
            company, erp_rows, my_rows, **tol
        )
    }


# ------------------------------------------------------------------ exact MARK
def test_exact_mark_matched():
    inv = mk_erp(mark=M, uid=_uid(1))
    my = mk_my(mark=M, uid=_uid(1))
    d = build_decisions(COMPANY_A, [inv], [my])
    assert len(d) == 1
    decision = d[0]
    assert decision.status.value == "matched"
    assert decision.match_method == MARK_EXACT
    assert decision.invoice_id == inv.id
    assert decision.mydata_record_id == my.id


# ------------------------------------------------------ one-cent amount mismatch
def test_amount_mismatch_one_cent_detected_by_default_tolerance():
    inv = mk_erp(mark=M, net="100.01", vat="24.00")
    my = mk_my(mark=M, net="100.00", vat="24.00")
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "amount_mismatch"
    assert d.amount_difference == Decimal("0.01")


def test_amount_tolerance_boundary_0_01_vs_0_00():
    inv = mk_erp(mark=M, net="100.01")
    my = mk_my(mark=M, net="100.00")
    # tolerance 0.00 -> mismatch; tolerance 0.01 -> equal boundary -> matched.
    strict = build_decisions(COMPANY_A, [inv], [my], amount_tolerance=Decimal("0.00"))[0]
    loose = build_decisions(
        COMPANY_A, [inv], [my], amount_tolerance=Decimal("0.01"))[0]
    assert strict.status.value == "amount_mismatch"
    assert loose.status.value == "matched"


# --------------------------------------------------------------------- VAT
def test_vat_mismatch():
    inv = mk_erp(mark=M, net="100.00", vat="13.00")
    my = mk_my(mark=M, net="100.00", vat="24.00")
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "vat_mismatch"
    assert d.vat_difference == Decimal("-11.00")


def test_vat_tolerance_boundary():
    inv = mk_erp(mark=M, net="100.00", vat="24.01")
    my = mk_my(mark=M, net="100.00", vat="24.00")
    strict = build_decisions(COMPANY_A, [inv], [my], vat_tolerance=Decimal("0.00"))[0]
    loose = build_decisions(
        COMPANY_A, [inv], [my], vat_tolerance=Decimal("0.01"))[0]
    assert strict.status.value == "vat_mismatch"
    assert loose.status.value == "matched"


# ---------------------------------------------------- classification mismatch
def test_classification_mismatch():
    inv = mk_erp(mark=M, net="100.00", vat="24.00", cls="102")
    my = mk_my(mark=M, net="100.00", vat="24.00", cls="301")
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "classification_mismatch"


# disputes precedence amount > vat > classification — no double count
def test_classification_not_flagged_when_amount_differs():
    inv = mk_erp(mark=M, net="100.01", vat="24.00", cls="102")
    my = mk_my(mark=M, net="100.00", vat="24.00", cls="301")
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "amount_mismatch"


# ------------------------------------------------------------------- UID fallback
def test_uid_fallback_when_mark_unavailable():
    inv = mk_erp(mark=None, uid=_uid(7))
    my = mk_my(mark=None, uid=_uid(7))
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "matched"
    assert d.match_method == UID_EXACT


# ----------------------------------------------------------------- composite
def test_composite_fallback_matches_on_tax_date_amounts():
    inv = mk_erp(mark=None, uid=None, issuer="111", receiver="222", net="500.00",
                 vat="120.00", issue_date=date(2026, 2, 10))
    my = mk_my(mark=None, uid=None, issuer="222", receiver="111", net="500.00",
               vat="120.00", issue_date=date(2026, 2, 10))
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "matched"
    assert d.match_method == COMPOSITE
    assert d.confidence == Decimal("0.8")


def test_composite_no_match_when_amount_differs():
    inv = mk_erp(mark=None, uid=None, net="500.00", issue_date=date(2026, 2, 10))
    my = mk_my(mark=None, uid=None, net="510.00", issue_date=date(2026, 2, 10))
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "missing_in_mydata"


# -------------------------------------------------------------- missing pairs
def test_missing_in_mydata_when_erp_only():
    inv = mk_erp(mark=None, uid=None)
    d = build_decisions(COMPANY_A, [inv], [])[0]
    assert d.status.value == "missing_in_mydata"
    assert d.invoice_id == inv.id
    assert d.mydata_record_id is None


def test_missing_in_erp_when_mydata_only():
    my = mk_my(mark="2000000000000999", uid=_uid(99))
    d = build_decisions(COMPANY_A, [], [my])[0]
    assert d.status.value == "missing_in_erp"
    assert d.mydata_record_id == my.id
    assert d.invoice_id is None


# ---------------------------------------------------------------- duplicates
def test_duplicate_canonical_selection_and_extra_rows():
    base = mk_erp(mark=M, uid=_uid(1), company=COMPANY_A, net="100.00")
    dup = mk_erp(mark=M, uid=_uid(2), company=COMPANY_B, net="200.00")
    my = mk_my(mark=M, uid=_uid(1), company=COMPANY_A, net="100.00")

    results = build_decisions(COMPANY_A, [base, dup], [my])
    a_status = {d.status.value for d in results if d.company_id == COMPANY_A}
    assert a_status == {"matched"}  # canonical not double-counted as duplicate

    results_b = build_decisions(COMPANY_B, [base, dup], [my])
    b_status = {d.status.value for d in results_b if d.company_id == COMPANY_B}
    assert b_status == {"duplicate_suspected"}

    # the dup decision carries the canonical reference in evidence
    dup_decision = [d for d in results_b if d.company_id == COMPANY_B][0]
    assert dup_decision.evidence["canonical_invoice_id"] == str(base.id)


def test_duplicate_within_same_company():
    base = mk_erp(mark=M, uid=_uid(1), net="100.00")
    dup = mk_erp(mark=M, uid=_uid(2), net="200.00", issue_date=date(2026, 1, 20))
    my = mk_my(mark=M, uid=_uid(1), net="100.00")
    results = build_decisions(COMPANY_A, [base, dup], [my])
    statuses = {d.status.value for d in results}
    assert statuses == {"matched", "duplicate_suspected"}


def test_cross_tenant_isolation_same_mark():
    # The same MARK value exists in two DIFFERENT tenants. Each tenant's
    # reconcile call sees only its own rows (the service filters by
    # tenant_id), so the shared MARK matches strictly within each tenant and
    # never leaks across. Engine-level isolation = per-tenant row sets.
    inv_a = mk_erp(mark=M, uid=_uid(1), company=COMPANY_A)
    my_a = mk_my(mark=M, uid=_uid(1), company=COMPANY_A)
    inv_b = mk_erp(mark=M, uid=_uid(2), company=COMPANY_B, net="300.00")
    my_b = mk_my(mark=M, uid=_uid(2), company=COMPANY_B, net="300.00")

    tenant_a = build_decisions(COMPANY_A, [inv_a], [my_a])
    assert len(tenant_a) == 1
    assert tenant_a[0].status.value == "matched"
    assert tenant_a[0].mydata_record_id == my_a.id

    tenant_b = build_decisions(COMPANY_B, [inv_b], [my_b])
    assert len(tenant_b) == 1
    assert tenant_b[0].status.value == "matched"
    assert tenant_b[0].mydata_record_id == my_b.id


# ----------------------------------------------------------- manual review
def test_ambiguous_uid_becomes_manual_review():
    inv = mk_erp(mark=None, uid=_uid(3))
    my1 = mk_my(mark=None, uid=_uid(3), net="100.00")
    my2 = mk_my(mark=None, uid=_uid(3), net="200.00")
    d = build_decisions(COMPANY_A, [inv], [my1, my2])[0]
    assert d.status.value == "manual_review"


def test_ambiguous_composite_becomes_manual_review():
    inv = mk_erp(mark=None, uid=None, issuer="111", receiver="222", net="500.00",
                 issue_date=date(2026, 2, 10))
    my1 = mk_my(mark=None, uid=None, issuer="111", receiver="222", net="500.00",
                issue_date=date(2026, 2, 10))
    my2 = mk_my(mark=None, uid=None, issuer="222", receiver="111", net="500.00",
                issue_date=date(2026, 2, 10))
    d = build_decisions(COMPANY_A, [inv], [my1, my2])[0]
    assert d.status.value == "manual_review"


# ---------------------------------------------------------- determinism / counts
def test_decisions_are_deterministic():
    rows = [
        mk_erp(mark=M, net="100.00"),
        mk_erp(mark=M, net="200.00", uid=_uid(9), issue_date=date(2026, 2, 1)),
        mk_erp(mark=None, uid=None),
    ]
    mys = [mk_my(mark=M, net="100.00")]
    first = [
        (d.status.value, str(d.invoice_id))
        for d in build_decisions(COMPANY_A, rows, mys)
    ]
    second = [
        (d.status.value, str(d.invoice_id))
        for d in build_decisions(COMPANY_A, list(reversed(rows)), mys)
    ]
    # internal sorting makes unordered input produce identical ordered output
    assert first == second


def test_all_decisions_count_one_per_erp_and_unmatched_mydata():
    # The blank-MARK ERP row is deliberately GENUINELY different from the
    # myDATA-only fixture (distinct net/VAT values), so the strict composite
    # fallback cannot pair them — the blank row must stay missing_in_mydata.
    invs = [
        mk_erp(mark="MARK-0", net="10.00"),
        mk_erp(mark=None, uid=None, net="10.50", vat="2.52"),
    ]
    mys = [mk_my(mark="MARK-0", net="10.00"), mk_my(mark="MARK-999", uid=_uid(5))]
    decisions = build_decisions(COMPANY_A, invs, mys)
    # 2 ERP → 2 decisions (matched + missing_in_mydata);
    # 1 unmatched myDATA → 1 decision (missing_in_erp).
    assert len(decisions) == 3
    statuses = sorted(d.status.value for d in decisions)
    assert statuses == ["matched", "missing_in_erp", "missing_in_mydata"]


def test_composite_fallback_matches_marked_mydata_when_fields_agree():
    # Positive proof for the strict composite fallback: a blank-MARK/missing-UID
    # ERP row MAY match a myDATA record that carries a MARK, as long as every
    # configured field agrees (tax pair, date, net, VAT, gross) and it is the
    # only candidate.
    inv = mk_erp(mark=None, uid=None, issuer="111", receiver="222", net="500.00",
                 vat="120.00", issue_date=date(2026, 2, 10))
    my = mk_my(mark="2000000000000123", uid=_uid(42), issuer="222", receiver="111",
               net="500.00", vat="120.00", issue_date=date(2026, 2, 10))
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "matched"
    assert d.match_method == COMPOSITE
    assert d.confidence == Decimal("0.8")


# ----------------------------------------------------- cross-company ownership
def test_cross_company_unique_mark_conflict_is_manual_review():
    # Same tenant, two companies, ONE ERP row and ONE myDATA row sharing a
    # unique MARK. This is an unresolved ownership conflict — it must become
    # manual_review with grounded evidence, never a silent matched pair.
    inv = mk_erp(mark=M, uid=_uid(1), company=COMPANY_A, net="100.00")
    my = mk_my(mark=M, uid=_uid(1), company=COMPANY_B, net="100.00")
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "manual_review"
    assert d.invoice_id == inv.id
    assert d.mydata_record_id == my.id
    assert d.evidence["erp_company_id"] == str(COMPANY_A)
    assert d.evidence["mydata_company_id"] == str(COMPANY_B)
    assert d.evidence["mark"] == M


def test_cross_company_unique_uid_conflict_is_manual_review():
    inv = mk_erp(mark=None, uid=_uid(77), company=COMPANY_A)
    my = mk_my(mark=None, uid=_uid(77), company=COMPANY_B)
    d = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d.status.value == "manual_review"
    assert d.evidence["uid"] == _uid(77)
    assert d.evidence["mydata_company_id"] == str(COMPANY_B)


def test_composite_never_matches_across_companies():
    # A blank-MARK ERP row of company A must not silently pair with an
    # all-fields-equal myDATA record of company B inside the same tenant.
    inv = mk_erp(mark=None, uid=None, company=COMPANY_A, net="500.00", vat="120.00",
                 issue_date=date(2026, 2, 10))
    my = mk_my(mark=None, uid=None, company=COMPANY_B, net="500.00", vat="120.00",
               issue_date=date(2026, 2, 10))
    d_a = build_decisions(COMPANY_A, [inv], [my])[0]
    assert d_a.status.value == "missing_in_mydata"
    # company B's record stays unmatched from B's own run
    d_b = build_decisions(COMPANY_B, [inv], [my])[0]
    assert d_b.status.value == "missing_in_erp"


def test_duplicate_group_additions_get_duplicate_suspected_exactly_once():
    # Three ERP rows share one MARK; the myDATA record belongs to the base
    # company. Only the ADDITIONAL (non-canonical) rows per company run get
    # duplicate_suspected — the canonical row matches and is never
    # double-counted as a duplicate.
    base = mk_erp(mark=M, uid=_uid(1), company=COMPANY_A, net="100.00")
    dup_b = mk_erp(mark=M, uid=_uid(2), company=COMPANY_B, net="200.00")
    dup_c = mk_erp(mark=M, uid=_uid(3), company=COMPANY_C, net="300.00")
    my = mk_my(mark=M, uid=_uid(1), company=COMPANY_A, net="100.00")

    # canonical company run → plain match, no duplicate flag
    a = build_decisions(COMPANY_A, [base, dup_b, dup_c], [my])
    assert [d.status.value for d in a] == ["matched"]

    # every ADDITIONAL row is duplicate_suspected exactly once, with the
    # canonical reference in its evidence
    for company in (COMPANY_B, COMPANY_C):
        decisions = build_decisions(company, [base, dup_b, dup_c], [my])
        assert [d.status.value for d in decisions] == ["duplicate_suspected"]
        assert decisions[0].evidence["canonical_invoice_id"] == str(base.id)