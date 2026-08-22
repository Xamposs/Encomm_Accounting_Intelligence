"""Company list/detail API tests: pagination, search, filters, sort allowlist,
tenant isolation and cross-tenant 404s.
"""

from __future__ import annotations

import uuid

from tests.conftest import tenant_header


async def _seed_portfolio(api_client, tenant_id: uuid.UUID, count: int = 12) -> None:
    """Import `count` deterministic Greek companies via the real pipeline."""
    lines = [
        "external_id,tax_id,legal_name,trade_name,legal_form,activity_codes,vat_regime,tax_office,status,risk_level",
    ]
    forms = [
        ("ΑΝΩΝΥΜΗ ΕΤΑΙΡΕΙΑ", "Α.Ε."),
        ("ΙΔΙΩΤΙΚΗ ΚΕΦΑΛΑΙΟΥΧΙΚΗ ΕΤΑΙΡΕΙΑ", "Ι.Κ.Ε."),
        ("ΟΜΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ", "Ο.Ε."),
        ("ΕΤΕΡΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ", "Ε.Ε."),
    ]
    statuses = ["active", "active", "active", "inactive"]
    risks = ["healthy", "healthy", "attention", "high"]
    for i in range(1, count + 1):
        legal_form, suffix = forms[i % 4]
        line = (
            f"C{i:03d},099{i:06d},ΕΠΙΧΕΙΡΗΣΗ {i} {suffix},ΕΠΩΝΥΜΙΑ {i},{legal_form},"
            f'"10.11;10.12",Κανονικό καθεστώς,ΑΘΗΝΩΝ,{statuses[i % 4]},{risks[i % 4]}'
        )
        lines.append(line)
    data = ("\n".join(lines) + "\n").encode("utf-8")
    resp = await api_client.post(
        "/api/v1/import/companies",
        headers=tenant_header(tenant_id),
        files={"file": ("portfolio.csv", data, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["rejected_rows"] == 0


async def test_list_pagination(api_client, tenants):
    await _seed_portfolio(api_client, tenants["a"], count=12)
    page1 = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"limit": 5, "offset": 0},
    )
    assert page1.status_code == 200
    body = page1.json()
    assert body["total"] == 12
    assert body["limit"] == 5
    assert body["offset"] == 0
    assert len(body["items"]) == 5

    page3 = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"limit": 5, "offset": 10},
    )
    assert len(page3.json()["items"]) == 2  # 12 - 10 = 2 remain
    ids = {item["id"] for item in page1.json()["items"]} | {
        item["id"] for item in page3.json()["items"]
    }
    assert len(ids) == 7


async def test_search_by_legal_name_trade_name_tax_id(api_client, tenants):
    await _seed_portfolio(api_client, tenants["a"], count=6)
    by_name = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"search": "ΕΠΙΧΕΙΡΗΣΗ 3"},
    )
    assert by_name.status_code == 200
    assert by_name.json()["total"] == 1
    assert by_name.json()["items"][0]["legal_name"].startswith("ΕΠΙΧΕΙΡΗΣΗ 3")

    by_trade = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"search": "ΕΠΩΝΥΜΙΑ 2"},
    )
    assert by_trade.json()["total"] == 1

    by_tax = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"search": "099000003"},
    )
    assert by_tax.json()["total"] == 1


async def test_filters_status_and_risk(api_client, tenants):
    await _seed_portfolio(api_client, tenants["a"], count=12)
    active = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"status": "inactive"},
    )
    assert active.json()["total"] == 3  # statuses[i % 4] with pattern

    # Risk is DERIVED state (Phase 3A): CSV risk columns are deliberately
    # ignored by the importer, so every imported company starts healthy/0 —
    # even when the source file carries "attention"/"high" strings.
    high = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"risk_level": "high"},
    )
    assert high.status_code == 200
    assert high.json()["total"] == 0
    assert all(
        item["risk_level"] == "healthy" and item["risk_score"] == 0
        for item in high.json()["items"]
    )

    combined = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"status": "active", "risk_level": "attention"},
    )
    assert combined.json()["total"] == 0


async def test_sort_allowlist_and_invalid_rejection(api_client, tenants):
    await _seed_portfolio(api_client, tenants["a"], count=8)
    for field in ["legal_name", "trade_name", "tax_id", "status",
                  "risk_score", "created_at", "updated_at"]:
        resp = await api_client.get(
            "/api/v1/companies",
            headers=tenant_header(tenants["a"]),
            params={"sort": field, "order": "desc"},
        )
        assert resp.status_code == 200, field

    invalid = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"sort": "legal_name; DROP TABLE client_companies"},
    )
    assert invalid.status_code == 400

    # Sorting direction works.
    asc = await api_client.get(
        "/api/v1/companies",
        headers=tenant_header(tenants["a"]),
        params={"sort": "tax_id", "order": "asc", "limit": 50},
    )
    tax_ids = [item["tax_id"] for item in asc.json()["items"]]
    assert tax_ids == sorted(tax_ids)


async def test_list_is_tenant_scoped(api_client, tenants):
    await _seed_portfolio(api_client, tenants["a"], count=4)
    resp_b = await api_client.get(
        "/api/v1/companies", headers=tenant_header(tenants["b"])
    )
    assert resp_b.json()["total"] == 0
    assert resp_b.json()["items"] == []


async def test_cross_tenant_detail_404(api_client, tenants):
    await _seed_portfolio(api_client, tenants["a"], count=2)
    list_a = await api_client.get(
        "/api/v1/companies", headers=tenant_header(tenants["a"])
    )
    company_id = list_a.json()["items"][0]["id"]

    # Owner tenant: 200.
    own = await api_client.get(
        f"/api/v1/companies/{company_id}", headers=tenant_header(tenants["a"])
    )
    assert own.status_code == 200
    assert own.json()["tax_id"]

    # Other tenant: 404 — never reveals existence.
    other = await api_client.get(
        f"/api/v1/companies/{company_id}", headers=tenant_header(tenants["b"])
    )
    assert other.status_code == 404


async def test_detail_missing_404(api_client, tenants):
    resp = await api_client.get(
        f"/api/v1/companies/{uuid.uuid4()}", headers=tenant_header(tenants["a"])
    )
    assert resp.status_code == 404