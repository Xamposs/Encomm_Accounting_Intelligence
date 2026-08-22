"""Findings + evidence API tests: filters, sort allowlist, detail, and strict
cross-tenant isolation (404) for evidence endpoints (Phase 3A Part E/H)."""

from __future__ import annotations

import uuid

from tests.conftest import tenant_header
from tests.test_digital_twin_api import _seed_company_with_data


async def _seed_and_reconcile(api_client, api_app, tenants):
    company_id = await _seed_company_with_data(api_app, tenants["a"])
    header = tenant_header(tenants["a"])
    await api_client.post(f"/api/v1/companies/{company_id}/reconcile", headers=header)
    return company_id, header


async def test_findings_filters(api_client, api_app, tenants):
    company_id, header = await _seed_and_reconcile(api_client, api_app, tenants)

    all_findings = await api_client.get("/api/v1/findings", headers=header)
    assert all_findings.json()["total"] == 1

    by_company = await api_client.get(
        "/api/v1/findings", headers=header, params={"company_id": company_id}
    )
    assert by_company.json()["total"] == 1

    by_severity = await api_client.get(
        "/api/v1/findings", headers=header, params={"severity": "high"}
    )
    assert by_severity.json()["total"] == 1
    by_low = await api_client.get(
        "/api/v1/findings", headers=header, params={"severity": "low"}
    )
    assert by_low.json()["total"] == 0

    by_status = await api_client.get(
        "/api/v1/findings", headers=header, params={"status": "open"}
    )
    assert by_status.json()["total"] == 1
    by_resolved = await api_client.get(
        "/api/v1/findings", headers=header, params={"status": "resolved"}
    )
    assert by_resolved.json()["total"] == 0

    by_rule = await api_client.get(
        "/api/v1/findings", headers=header, params={"rule_code": "RECON-003"}
    )
    assert by_rule.json()["total"] == 1
    other_rule = await api_client.get(
        "/api/v1/findings", headers=header, params={"rule_code": "VAT-002"}
    )
    assert other_rule.json()["total"] == 0

    # invalid sort field -> 400 with Greek detail
    bad = await api_client.get(
        "/api/v1/findings", headers=header, params={"sort": "evidence"}
    )
    assert bad.status_code == 400
    assert "ταξινόμησης" in bad.json()["detail"]


async def test_findings_pagination_and_sort(api_client, api_app, tenants):
    company_id, header = await _seed_and_reconcile(api_client, api_app, tenants)
    page = await api_client.get(
        "/api/v1/findings", headers=header, params={"limit": 1, "offset": 0, "sort": "detected_at"}
    )
    assert page.status_code == 200
    assert page.json()["total"] == 1
    assert len(page.json()["items"]) == 1


async def test_finding_detail_404_for_other_tenant(api_client, api_app, tenants):
    _, header_a = await _seed_and_reconcile(api_client, api_app, tenants)
    flist = await api_client.get("/api/v1/findings", headers=header_a)
    finding_id = flist.json()["items"][0]["id"]

    detail = await api_client.get(
        f"/api/v1/findings/{finding_id}", headers=header_a
    )
    assert detail.status_code == 200
    assert detail.json()["rule_code"] == "RECON-003"

    # tenant B must not see tenant A's finding
    cross = await api_client.get(
        f"/api/v1/findings/{finding_id}", headers=tenant_header(tenants["b"])
    )
    assert cross.status_code == 404


async def test_evidence_invoice_cross_tenant_404(api_client, api_app, tenants):
    _, header_a = await _seed_and_reconcile(api_client, api_app, tenants)
    flist = await api_client.get("/api/v1/findings", headers=header_a)
    invoice_id = flist.json()["items"][0]["evidence"]["invoice_id"]

    own = await api_client.get(f"/api/v1/invoices/{invoice_id}", headers=header_a)
    assert own.status_code == 200
    assert own.json()["id"] == invoice_id

    # tenant B: the same invoice id is indistinguishable from a missing one
    cross = await api_client.get(
        f"/api/v1/invoices/{invoice_id}", headers=tenant_header(tenants["b"])
    )
    assert cross.status_code == 404
    assert "βρέθηκε" in cross.json()["detail"]


async def test_evidence_mydata_cross_tenant_404(api_client, api_app, tenants):
    _, header_a = await _seed_and_reconcile(api_client, api_app, tenants)
    flist = await api_client.get("/api/v1/findings", headers=header_a)
    mydata_id = flist.json()["items"][0]["evidence"]["mydata_record_id"]

    own = await api_client.get(f"/api/v1/mydata-records/{mydata_id}", headers=header_a)
    assert own.status_code == 200
    assert own.json()["mark"] == "MARK-A2"

    cross = await api_client.get(
        f"/api/v1/mydata-records/{mydata_id}", headers=tenant_header(tenants["b"])
    )
    assert cross.status_code == 404


async def test_unknown_finding_and_evidence_404(api_client, api_app, tenants):
    header = tenant_header(tenants["a"])
    for url in (f"/api/v1/findings/{uuid.uuid4()}",
                f"/api/v1/invoices/{uuid.uuid4()}",
                f"/api/v1/mydata-records/{uuid.uuid4()}"):
        resp = await api_client.get(url, headers=header)
        assert resp.status_code == 404