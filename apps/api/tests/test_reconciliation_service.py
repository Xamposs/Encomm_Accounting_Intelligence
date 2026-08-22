"""Reconciliation service + risk engine integration tests (Phase 3A Part H).

These run against the in-memory SQLite schema and drive the real service
(load cache → build decisions → persist run/results/findings → recompute risk).
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from encomm_domain.enums import FindingStatus, RiskLevel
from sqlalchemy import select

from app.models.company import ClientCompany
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.risk import RiskEvent
from app.models.tenant import Tenant
from app.services.reconciliation import load_reconciliation_cache, run_company_reconciliation

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _uid(i: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_OID, f"service-{i}"))


async def _seed(db, *, company_id, mark=None, uid=None, net="100.00", vat="24.00",
                cls="301", with_mydata=True, my_net=None, my_vat=None, my_cls=None,
                tenant_id=None):
    """Create one Invoice (+ optional MyDataRecord) for a company."""
    my_net = my_net if my_net is not None else net
    my_vat = my_vat if my_vat is not None else vat
    my_cls = my_cls if my_cls is not None else cls
    inv = Invoice(
        tenant_id=tenant_id, company_id=company_id, source="erp",
        source_external_id=f"INV-{mark or uid or _uid(hash(str(company_id))+1)[:8]}",
        mark=mark, uid=uid, issuer_tax_id="111", receiver_tax_id="222",
        invoice_type="Τιμολόγιο πώλησης", issue_date=date(2026, 1, 15),
        net_amount=Decimal(net), vat_amount=Decimal(vat),
        gross_amount=Decimal(net) + Decimal(vat), classification_code=cls,
        status="issued", raw_payload={}, raw_payload_checksum="x",
    )
    db.add(inv)
    await db.flush()
    if with_mydata and mark:
        db.add(MyDataRecord(
            tenant_id=tenant_id, company_id=company_id, source="mydata",
            mark=mark, uid=uid, record_type="Αρχική έκδοση",
            issue_date=date(2026, 1, 15), issuer_tax_id="111", receiver_tax_id="222",
            net_amount=Decimal(my_net), vat_amount=Decimal(my_vat),
            gross_amount=Decimal(my_net) + Decimal(my_vat), classification=my_cls,
            raw_payload={}, raw_payload_checksum="y",
        ))
    await db.flush()
    return inv


async def _make_tenant(db) -> uuid.UUID:
    tenant = Tenant(name="Τ ΕΣΤ", tax_id="099999999")
    db.add(tenant)
    await db.flush()
    return tenant.id


async def _make_company(db, tenant_id) -> uuid.UUID:
    company = ClientCompany(
        tenant_id=tenant_id, tax_id="099444444", legal_name="Company X",
        status="active", risk_level=RiskLevel.HEALTHY, risk_score=0,
    )
    db.add(company)
    await db.flush()
    return company.id


async def _run(db, tenant_id, company_id):
    cache = await load_reconciliation_cache(db, tenant_id=tenant_id)
    return await run_company_reconciliation(
        db, tenant_id=tenant_id, company_id=company_id, cache=cache)


# ------------------------------------------------------------- full scenario
async def test_full_company_run_produces_exact_statuses_and_findings(db_session):
    tenant_id = await _make_tenant(db_session)
    company_id = await _make_company(db_session, tenant_id)

    # matched
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M1", net="100.00")
    # missing_in_mydata — blank MARK/UID AND genuinely different amounts, so
    # the strict composite fallback has no candidate to pair it with
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark=None, uid=None,
                with_mydata=False, net="10.00")
    # amount
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M3",
                net="100.00", my_net="100.01")
    # vat
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M4",
                vat="24.00", my_vat="13.00")
    # cls
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M5",
                cls="102", my_cls="301")
    # ERP with mark, no myDATA → missing
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id,
                mark="M6unique", with_mydata=False)
    # duplicate pair: base + extra row + shared myDATA record
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M7", net="200.00")
    dup = Invoice(
        tenant_id=tenant_id, company_id=company_id, source="erp",
        source_external_id="INV-DUP", mark="M7", uid=_uid(99),
        issuer_tax_id="111", receiver_tax_id="222", invoice_type="Τιμολόγιο πώλησης",
        issue_date=date(2026, 1, 20), net_amount=Decimal("250.00"),
        vat_amount=Decimal("60.00"), gross_amount=Decimal("310.00"),
        classification_code="301", status="issued", raw_payload={}, raw_payload_checksum="z",
    )
    db_session.add(dup)
    await db_session.flush()
    # myDATA-only record → missing_in_erp
    db_session.add(MyDataRecord(
        tenant_id=tenant_id, company_id=company_id, source="mydata",
        mark="M8-only", uid=_uid(50), record_type="Αρχική έκδοση",
        issue_date=date(2026, 1, 15), issuer_tax_id="111", receiver_tax_id="222",
        net_amount=Decimal("55.00"), vat_amount=Decimal("13.20"),
        gross_amount=Decimal("68.20"), classification="301",
    ))
    await db_session.flush()

    outcome = await _run(db_session, tenant_id, company_id)

    counters = outcome.counters
    assert counters["matched"] == 2  # M1 + M7-canonical (never double-counted)
    assert counters["missing_in_mydata"] == 2  # empty-mark + marked-but-no-mydata
    assert counters["missing_in_erp"] == 1
    assert counters["amount_mismatch"] == 1
    assert counters["vat_mismatch"] == 1
    assert counters["classification_mismatch"] == 1
    assert counters["duplicate_suspected"] == 1
    assert counters["manual_review"] == 0
    assert outcome.status.value == "completed"

    # 8 episodic ERP rows + 1 myDATA-only = 9 decisions → 9 results
    results = (await db_session.scalars(select(ReconciliationResult))).all()
    assert len(results) == 9

    # findings: one per discrepancy — the two missing ERP invoices create TWO
    # RECON-001 findings, every other rule appears once → 7 findings, 6 rules
    findings = (await db_session.scalars(select(Finding))).all()
    assert len(findings) == 7
    codes = {f.rule_id for f in findings}
    assert len(codes) == 6

    # every finding's evidence references REAL invoice/myDATA ids — the
    # duplicate-suspected evidence carries canonical_invoice_id and
    # duplicate_invoice_id instead of the generic keys
    for f in findings:
        keys = set(f.evidence)
        assert keys & {"invoice_id", "mydata_record_id",
                       "canonical_invoice_id", "duplicate_invoice_id"}, f.evidence

    # risk was computed & persisted
    company = await db_session.get(ClientCompany, company_id)
    assert company.risk_score > 0
    events = (await db_session.scalars(select(RiskEvent))).all()
    assert len(events) == 1  # 0 -> positive = one change


# ----------------------------------------------------- idempotency / determinism
async def test_repeated_run_no_duplicate_findings_no_new_risk_event(db_session):
    tenant_id = await _make_tenant(db_session)
    company_id = await _make_company(db_session, tenant_id)
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M9",
                net="100.00", my_net="100.01")

    first = await _run(db_session, tenant_id, company_id)
    assert first.findings_created == 1  # RECON-003
    risk_after_first = (await db_session.get(ClientCompany, company_id)).risk_score

    second = await _run(db_session, tenant_id, company_id)
    assert second.findings_created == 0
    assert second.findings_updated == 0

    findings = (await db_session.scalars(select(Finding))).all()
    assert len(findings) == 1  # no duplicates
    assert (await db_session.get(ClientCompany, company_id)).risk_score == risk_after_first

    events = (await db_session.scalars(select(RiskEvent))).all()
    assert len(events) == 1  # no change → no second event

    # two runs exist, latest holds completed counters identical to first
    runs = (await db_session.scalars(select(ReconciliationRun))).all()
    assert len(runs) == 2
    assert runs[-1].counters["amount_mismatch"] == runs[0].counters["amount_mismatch"] == 1


# ------------------------------------------------------------ stale resolution
async def test_stale_finding_resolved_when_evidence_disappears(db_session):
    tenant_id = await _make_tenant(db_session)
    company_id = await _make_company(db_session, tenant_id)
    inv = await _seed(db_session, tenant_id=tenant_id, company_id=company_id,
                      mark="M10", net="100.00", my_net="100.01")

    await _run(db_session, tenant_id, company_id)
    finding = (await db_session.scalars(select(Finding))).one()
    assert finding.status == FindingStatus.OPEN

    # remove the ERP invoice → the amount mismatch no longer exists
    await db_session.delete(inv)
    await db_session.commit()

    await _run(db_session, tenant_id, company_id)
    await db_session.refresh(finding)
    assert finding.status == FindingStatus.RESOLVED
    assert finding.resolved_at is not None


# --------------------------------------------------------- risk event gating
async def test_risk_score_updates_and_event_creation_gating(db_session):
    tenant_id = await _make_tenant(db_session)
    company_id = await _make_company(db_session, tenant_id)
    # matched-only company → stays healthy/0, no event
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M11", net="100.00")
    await _run(db_session, tenant_id, company_id)
    assert (await db_session.get(ClientCompany, company_id)).risk_score == 0
    assert (await db_session.scalars(select(RiskEvent))).all() == []

    # now introduce a high finding → score changes → one event
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id, mark="M12",
                net="50.00", my_net="51.00")
    await _run(db_session, tenant_id, company_id)
    company = await db_session.get(ClientCompany, company_id)
    assert company.risk_score == 10  # one HIGH (+10), 1 category
    events = (await db_session.scalars(select(RiskEvent))).all()
    assert len(events) == 1
    assert events[0].previous_score == 0
    assert events[0].new_score == 10
    assert events[0].payload["score"] == 10


# ------------------------------------------------- manifest-vs-generator parity
async def test_small_generator_manifest_counts_match_tenant_reconciliation(tmp_path, db_session):
    """Generate the small dataset, import it, reconcile tenant-wide, and assert
    the six intentional discrepancy counts equal manifest.json exactly."""
    from app.synthetic import SyntheticGenerator

    out = tmp_path
    gen = SyntheticGenerator(seed=20260822)
    manifest = gen.write_small(out)

    from app.services.imports import (
        import_companies_csv,
        import_invoices_csv,
        import_mydata_csv,
    )

    tenant_id = await _make_tenant(db_session)
    for kind, fn in (("companies", "companies.csv"),
                     ("invoices", "invoices.csv"),
                     ("mydata", "mydata_records.csv")):
        loader = {"companies": import_companies_csv,
                  "invoices": import_invoices_csv,
                  "mydata": import_mydata_csv}[kind]
        data = (out / fn).read_bytes()
        result = await loader(db_session, tenant_id=tenant_id, filename=fn, data=data)
        assert result.rejected_rows == 0, kind

    company_ids = list((await db_session.execute(select(ClientCompany.id))).scalars().all())
    assert len(company_ids) == 20

    cache = await load_reconciliation_cache(db_session, tenant_id=tenant_id)
    totals = {s: 0 for s in ("matched", "missing_in_mydata", "missing_in_erp",
                             "amount_mismatch", "vat_mismatch",
                             "classification_mismatch", "duplicate_suspected",
                             "manual_review")}
    for company_id in company_ids:
        outcome = await run_company_reconciliation(
            db_session, tenant_id=tenant_id, company_id=company_id, cache=cache)
        for key, value in outcome.counters.items():
            totals[key] += value

    assert totals["missing_in_mydata"] == manifest["discrepancies"]["missing_in_mydata"] == 75
    assert totals["missing_in_erp"] == manifest["discrepancies"]["missing_in_erp"] == 125
    assert totals["amount_mismatch"] == manifest["discrepancies"]["amount_difference"] == 90
    assert totals["vat_mismatch"] == manifest["discrepancies"]["vat_difference"] == 90
    assert (
        totals["classification_mismatch"]
        == manifest["discrepancies"]["classification_difference"]
        == 70
    )
    assert totals["duplicate_suspected"] == manifest["discrepancies"]["suspected_duplicate"] == 50
    assert totals["manual_review"] == 0


# ------------------------------------------- stale resolution, corrected evidence
async def test_stale_finding_resolved_when_corrected_and_risk_recalculated(db_session):
    tenant_id = await _make_tenant(db_session)
    company_id = await _make_company(db_session, tenant_id)
    # first run: amount mismatch → one RECON-003 finding, score 10
    await _seed(db_session, tenant_id=tenant_id, company_id=company_id,
                mark="M20", net="100.00", my_net="100.01")
    first = await _run(db_session, tenant_id, company_id)
    assert first.findings_created == 1

    finding = (await db_session.scalars(select(Finding))).one()
    assert finding.status == FindingStatus.OPEN
    assert (await db_session.get(ClientCompany, company_id)).risk_score == 10

    # source evidence is CORRECTED: the myDATA amounts now match the ERP
    mydata = (await db_session.scalars(select(MyDataRecord))).one()
    mydata.net_amount = Decimal("100.00")
    mydata.gross_amount = Decimal("124.00")
    await db_session.commit()

    # second run: the pair is now clean → NO applicable finding spec at all.
    # The old open finding must become resolved (no early return on an empty
    # spec list), risk recalculated to 0, and NOTHING duplicated.
    second = await _run(db_session, tenant_id, company_id)
    assert second.findings_created == 0
    assert second.counters["amount_mismatch"] == 0
    assert second.counters["matched"] == 1

    await db_session.refresh(finding)
    assert finding.status == FindingStatus.RESOLVED
    assert finding.resolved_at is not None

    company = await db_session.get(ClientCompany, company_id)
    assert company.risk_score == 0
    assert company.risk_level == RiskLevel.HEALTHY

    findings = (await db_session.scalars(select(Finding))).all()
    assert len(findings) == 1  # no duplicate created

    events = (await db_session.scalars(select(RiskEvent))).all()
    assert len(events) == 2  # 0 → 10 (first run) and 10 → 0 (correction)
    assert events[-1].previous_score == 10
    assert events[-1].new_score == 0


# ------------------------------------------------- cross-company ownership safety
async def test_cross_company_unique_mark_conflict_is_manual_review_result(db_session):
    tenant_id = await _make_tenant(db_session)
    company_a = await _make_company(db_session, tenant_id)
    company_b = ClientCompany(
        tenant_id=tenant_id, tax_id="099444445", legal_name="Company Y",
        status="active", risk_level=RiskLevel.HEALTHY, risk_score=0,
    )
    db_session.add(company_b)
    await db_session.flush()

    # company A issues an ERP invoice with a unique MARK…
    inv = Invoice(
        tenant_id=tenant_id, company_id=company_a, source="erp",
        source_external_id="INV-X1", mark="MARK-X1", uid=_uid(1),
        issuer_tax_id="111", receiver_tax_id="222",
        invoice_type="Τιμολόγιο πώλησης", issue_date=date(2026, 1, 15),
        net_amount=Decimal("100.00"), vat_amount=Decimal("24.00"),
        gross_amount=Decimal("124.00"), classification_code="301",
        status="issued", raw_payload={}, raw_payload_checksum="x",
    )
    db_session.add(inv)
    # …while company B owns the myDATA record carrying that MARK
    db_session.add(MyDataRecord(
        tenant_id=tenant_id, company_id=company_b.id, source="mydata",
        mark="MARK-X1", uid=_uid(1), record_type="Αρχική έκδοση",
        issue_date=date(2026, 1, 15), issuer_tax_id="111", receiver_tax_id="222",
        net_amount=Decimal("100.00"), vat_amount=Decimal("24.00"),
        gross_amount=Decimal("124.00"), classification="301",
        raw_payload={}, raw_payload_checksum="y",
    ))
    await db_session.flush()

    outcome = await _run(db_session, tenant_id, company_a)
    assert outcome.counters["manual_review"] == 1
    assert outcome.counters["matched"] == 0

    result = (await db_session.scalars(select(ReconciliationResult))).one()
    assert result.status.value == "manual_review"
    assert result.invoice_id == inv.id
    assert result.evidence["mydata_company_id"] == str(company_b.id)
    assert result.evidence["erp_company_id"] == str(company_a)

    # no finding is auto-created for the review queue (manual_review is not a
    # rule-backed discrepancy), and risk stays at the neutral baseline
    assert (await db_session.scalars(select(Finding))).all() == []
    assert (await db_session.get(ClientCompany, company_a)).risk_score == 0