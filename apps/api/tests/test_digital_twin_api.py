"""API tests: reconcile, reconciliation list, digital twin, financial summary,
findings list/detail, and cross-tenant isolation (Phase 3A Part E/F/H)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from encomm_domain.enums import RiskLevel

from app.models.company import ClientCompany
from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.models.transaction import AccountingTransaction
from tests.conftest import tenant_header


async def _seed_company_with_data(api_app, tenant_id, *, with_uhdy_data=True):
    """Create one company + invoices/mydata/transactions for tenant_id."""
    factory = api_app.state.session_factory
    async with factory() as session:
        company = ClientCompany(
            tenant_id=tenant_id, tax_id="099333333", legal_name="ΕΤΑΙΡΕΙΑ ΔΕΙΓΜΑ Α.Ε.",
            status="active", risk_level=RiskLevel.HEALTHY, risk_score=0,
        )
        session.add(company)
        await session.flush()

        inv = Invoice(
            tenant_id=tenant_id, company_id=company.id, source="erp",
            source_external_id="INV-A1", mark="MARK-A1", uid="UID-A1",
            issuer_tax_id="111", receiver_tax_id="222",
            invoice_type="Τιμολόγιο πώλησης", issue_date=date(2026, 1, 10),
            net_amount=Decimal("120.00"), vat_amount=Decimal("28.80"),
            gross_amount=Decimal("148.80"), classification_code="301",
        )
        session.add(inv)
        # matched pair: MARK-A1 gets its intended myDATA record (identical
        # amounts) — the fixture must be internally consistent with the test
        # expectations (one matched result, one amount mismatch, one finding).
        session.add(MyDataRecord(
            tenant_id=tenant_id, company_id=company.id, source="mydata",
            mark="MARK-A1", uid="UID-A1", record_type="Αρχική έκδοση",
            issue_date=date(2026, 1, 10), issuer_tax_id="111", receiver_tax_id="222",
            net_amount=Decimal("120.00"), vat_amount=Decimal("28.80"),
            gross_amount=Decimal("148.80"), classification="301",
        ))

        # amount mismatch pair (same mark, one-cent drift)
        inv2 = Invoice(
            tenant_id=tenant_id, company_id=company.id, source="erp",
            source_external_id="INV-A2", mark="MARK-A2", uid="UID-A2",
            issuer_tax_id="111", receiver_tax_id="222",
            invoice_type="Τιμολόγιο πώλησης", issue_date=date(2026, 1, 11),
            net_amount=Decimal("100.01"), vat_amount=Decimal("24.00"),
            gross_amount=Decimal("124.01"), classification_code="301",
        )
        session.add(inv2)
        session.add(MyDataRecord(
            tenant_id=tenant_id, company_id=company.id, source="mydata",
            mark="MARK-A2", uid="UID-A2", record_type="Αρχική έκδοση",
            issue_date=date(2026, 1, 11), issuer_tax_id="111", receiver_tax_id="222",
            net_amount=Decimal("100.00"), vat_amount=Decimal("24.00"),
            gross_amount=Decimal("124.00"), classification="301",
        ))

        def _tx(external_id, ttype, amount, vat, when):
            return AccountingTransaction(
                tenant_id=tenant_id, company_id=company.id, source="erp",
                source_external_id=external_id, transaction_type=ttype,
                transaction_date=datetime(2026, 1, when, 12, 0, tzinfo=UTC),
                amount=Decimal(amount), vat_amount=Decimal(vat),
                counterparty_tax_id="333", category="Έσοδα", reference="INV",
            )

        session.add(_tx("TRX-A1", "Πώληση", "500.00", "120.00", 5))
        session.add(_tx("TRX-A2", "Αγορά", "200.00", "48.00", 6))
        session.add(_tx("TRX-A3", "Επιστροφή", "30.00", "7.20", 7))
        await session.commit()
        return company.id


async def test_reconcile_and_read_back(api_client, api_app, tenants):
    company_id = await _seed_company_with_data(api_app, tenants["a"])
    header = tenant_header(tenants["a"])

    resp = await api_client.post(f"/api/v1/companies/{company_id}/reconcile", headers=header)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "run_id" in body
    assert body["status"] == "completed"
    assert body["counters"]["amount_mismatch"] == 1
    assert body["counters"]["matched"] == 1
    assert body["findings_created"] == 1  # RECON-003 only
    assert body["risk_score"] == 10
    assert body["risk_level"] == "healthy"
    assert body["duration"] >= 0

    # findings created for this company
    findings = await api_client.get(
        "/api/v1/findings", headers=header, params={"company_id": company_id}
    )
    assert findings.status_code == 200, findings.text
    assert findings.json()["total"] == 1
    item = findings.json()["items"][0]
    assert item["rule_code"] == "RECON-003"
    assert item["severity"] == "high"
    assert "invoice_id" in item["evidence"]
    assert "mydata_record_id" in item["evidence"]


async def test_reconciliation_list(api_client, api_app, tenants):
    company_id = await _seed_company_with_data(api_app, tenants["a"])
    header = tenant_header(tenants["a"])
    await api_client.post(f"/api/v1/companies/{company_id}/reconcile", headers=header)

    resp = await api_client.get(
        f"/api/v1/companies/{company_id}/reconciliation", headers=header
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["latest_run"]["counters"]["amount_mismatch"] == 1
    assert body["total"] == 2  # 2 ERP invoices → 2 results
    assert {r["status"] for r in body["items"]} == {"matched", "amount_mismatch"}

    filtered = await api_client.get(
        f"/api/v1/companies/{company_id}/reconciliation",
        headers=header, params={"status": "amount_mismatch"},
    )
    assert filtered.json()["total"] == 1


async def test_digital_twin_and_financial_summary(api_client, api_app, tenants):
    company_id = await _seed_company_with_data(api_app, tenants["a"])
    header = tenant_header(tenants["a"])
    await api_client.post(f"/api/v1/companies/{company_id}/reconcile", headers=header)

    twin = await api_client.get(
        f"/api/v1/companies/{company_id}/digital-twin", headers=header
    )
    assert twin.status_code == 200
    data = twin.json()
    assert data["company"]["legal_name"].endswith("Α.Ε.")
    # financials: revenue=500 (Πώληση), expenses=200 (Αγορά),
    # returns=30 shown separately (never folded into revenue/expenses)
    assert data["financial_summary"]["revenue"] == "500.00"
    assert data["financial_summary"]["expenses"] == "200.00"
    assert data["financial_summary"]["returns"] == "30.00"
    assert data["financial_summary"]["vat_output"] == "120.00"
    assert data["financial_summary"]["vat_input"] == "48.00"
    assert data["financial_summary"]["invoice_count"] == 2
    assert data["financial_summary"]["transaction_count"] == 3
    # risk + reconciliation state
    assert data["risk"]["score"] == 10
    assert data["risk"]["open_findings_by_severity"]["high"] == 1
    assert data["reconciliation"]["counters"]["amount_mismatch"] == 1
    # audit readiness unavailable (Pre-Audit not implemented)
    assert data["audit_readiness"]["score"] is None
    assert data["audit_readiness"]["status"] == "unavailable"
    assert data["data_limitations"]

    fs = await api_client.get(
        f"/api/v1/companies/{company_id}/financial-summary", headers=header
    )
    assert fs.status_code == 200
    assert fs.json()["financial_summary"]["revenue"] == "500.00"


async def test_digital_twin_period_filter_hidden_month(api_client, api_app, tenants):
    company_id = await _seed_company_with_data(api_app, tenants["a"])
    header = tenant_header(tenants["a"])
    # transactions are Jan 2026; a February period yields zero revenue
    fs = await api_client.get(
        f"/api/v1/companies/{company_id}/financial-summary",
        headers=header, params={"period": "2026-02"},
    )
    assert fs.json()["financial_summary"]["revenue"] == "0.00"


async def test_reconcile_and_twin_404_for_other_tenant(api_client, api_app, tenants):
    # a company that belongs to tenant A must be invisible to tenant B
    resp = await api_client.get(
        f"/api/v1/companies/{uuid.uuid4()}", headers=tenant_header(tenants["b"])
    )
    assert resp.status_code == 404

    company_id = await _seed_company_with_data(api_app, tenants["a"])
    cross = await api_client.get(
        f"/api/v1/companies/{company_id}/digital-twin", headers=tenant_header(tenants["b"])
    )
    assert cross.status_code == 404

    cross_reconcile = await api_client.post(
        f"/api/v1/companies/{company_id}/reconcile", headers=tenant_header(tenants["b"])
    )
    assert cross_reconcile.status_code == 404