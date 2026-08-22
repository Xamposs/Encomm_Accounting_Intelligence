"""Import endpoint + service tests: validation, idempotency, batch tracking,
sanitized errors, and — critically — tenant isolation (A cannot read/mutate B).
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from app.models.company import ClientCompany
from app.models.import_batch import ImportBatch
from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.models.transaction import AccountingTransaction
from tests.conftest import tenant_header

COMPANIES_CSV = "\n".join(
    [
        "external_id,tax_id,legal_name,trade_name,legal_form,activity_codes,vat_regime,tax_office,status",
        'C-1,099000001,ΑΛΦΑ Α.Ε.,Άλφα,ΑΝΩΝΥΜΗ ΕΤΑΙΡΕΙΑ,"10.11;10.12",Κανονικό καθεστώς,ΑΘΗΝΩΝ,active',
        'C-2,099000002,ΒΗΤΑ Ι.Κ.Ε.,Βήτα,ΙΔΙΩΤΙΚΗ ΚΕΦΑΛΑΙΟΥΧΙΚΗ ΕΤΑΙΡΕΙΑ,"47.11",Κανονικό καθεστώς,ΠΕΙΡΑΙΩΣ,active',
        'C-3,099000003,ΓΑΜΜΑ Ο.Ε.,Γάμμα,ΟΜΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ,"01.11",Ειδικό καθεστώς αγροτών,ΗΡΑΚΛΕΙΟΥ,inactive',
    ]
).encode()

INVOICES_CSV = "\n".join(
    [
        "external_id,company_external_id,mark,uid,issuer_tax_id,receiver_tax_id,invoice_type,issue_date,net_amount,vat_amount,gross_amount,currency,classification_code,status",
        "INV-1,C-1,,,099000001,099111111,Τιμολόγιο πώλησης,2026-06-03,1000.00,240.00,1240.00,EUR,301,paid",
        "INV-2,C-1,3000000000000001,uid-1,099000001,099222222,Τιμολόγιο πώλησης,2026-06-04,500.00,120.00,620.00,EUR,301,issued",
        "INV-3,C-2,3000000000000002,uid-2,099000002,099333333,Τιμολόγιο παροχής υπηρεσιών,2026-06-05,2000.00,480.00,2480.00,EUR,302,issued",
    ]
).encode()

MYDATA_CSV = "\n".join(
    [
        "mark,uid,company_external_id,record_type,issue_date,issuer_tax_id,receiver_tax_id,net_amount,vat_amount,gross_amount,classification",
        "3000000000000001,uid-1,C-1,Αρχική έκδοση,2026-06-04,099000001,099222222,500.00,120.00,620.00,301",
        "3000000000000002,uid-2,C-2,Αρχική έκδοση,2026-06-05,099000002,099333333,2000.00,480.00,2480.00,302",
        "3000000000000003,uid-3,C-3,Αρχική έκδοση,2026-06-06,099000003,099444444,800.00,192.00,992.00,102",
    ]
).encode()

TRANSACTIONS_CSV = "\n".join(
    [
        "external_id,company_external_id,transaction_type,date,amount,vat_amount,counterparty_tax_id,category,reference",
        "TRX-1,C-1,Πώληση,2026-06-03,1000.00,240.00,099888888,Έσοδα,INV-1",
        "TRX-2,C-1,Αγορά,2026-06-04,500.00,120.00,099777777,Πρώτες ύλες,PO-7",
        "TRX-3,C-2,Πώληση,2026-06-05,2000.00,480.00,099666666,Έσοδα,INV-3",
    ]
).encode()

BAD_AMOUNT_CSV = "\n".join(
    [
        "external_id,company_external_id,mark,uid,issuer_tax_id,receiver_tax_id,invoice_type,issue_date,net_amount,vat_amount,gross_amount,currency,classification_code,status",
        "INV-9,C-1,,,099000001,099888111,Τιμολόγιο πώλησης,2026-06-03,abc,240.00,1240.00,EUR,301,issued",
    ]
).encode()


async def _seed_companies(api_client, tenant_id: uuid.UUID) -> None:
    resp = await api_client.post(
        "/api/v1/import/companies",
        headers=tenant_header(tenant_id),
        files={"file": ("companies.csv", COMPANIES_CSV, "text/csv")},
    )
    assert resp.status_code == 200, resp.text


async def _count(api_app, model, tenant_id: uuid.UUID) -> int:
    factory = api_app.state.session_factory
    async with factory() as session:
        return (
            await session.scalar(
                select(func.count()).select_from(model).where(model.tenant_id == tenant_id)
            )
        ) or 0


# --------------------------------------------------------------------------- companies


async def test_companies_import_creates_tenant_scoped_rows(api_client, api_app, tenants):
    await _seed_companies(api_client, tenants["a"])
    assert await _count(api_app, ClientCompany, tenants["a"]) == 3
    # Tenant B sees nothing.
    assert await _count(api_app, ClientCompany, tenants["b"]) == 0


async def test_import_result_shape(api_client, tenants):
    resp = await api_client.post(
        "/api/v1/import/companies",
        headers=tenant_header(tenants["a"]),
        files={"file": ("companies.csv", COMPANIES_CSV, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "completed"
    assert body["total_rows"] == 3
    assert body["imported_rows"] == 3
    assert body["rejected_rows"] == 0
    assert body["validation_errors"] == []
    assert uuid.UUID(body["batch_id"])  # valid uuid


async def test_invoices_import_and_counters(api_client, api_app, tenants):
    await _seed_companies(api_client, tenants["a"])
    resp = await api_client.post(
        "/api/v1/import/invoices",
        headers=tenant_header(tenants["a"]),
        files={"file": ("invoices.csv", INVOICES_CSV, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "completed"
    assert body["total_rows"] == 3
    assert body["imported_rows"] == 3
    assert await _count(api_app, Invoice, tenants["a"]) == 3


async def test_mydata_and_transactions_imports(api_client, api_app, tenants):
    await _seed_companies(api_client, tenants["a"])
    for path, data in [
        ("/api/v1/import/mydata", MYDATA_CSV),
        ("/api/v1/import/transactions", TRANSACTIONS_CSV),
    ]:
        resp = await api_client.post(
            path,
            headers=tenant_header(tenants["a"]),
            files={"file": ("import.csv", data, "text/csv")},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["imported_rows"] == 3
    assert await _count(api_app, MyDataRecord, tenants["a"]) == 3
    assert await _count(api_app, AccountingTransaction, tenants["a"]) == 3


async def test_reimport_is_idempotent(api_client, api_app, tenants):
    await _seed_companies(api_client, tenants["a"])
    first = await api_client.post(
        "/api/v1/import/invoices",
        headers=tenant_header(tenants["a"]),
        files={"file": ("invoices.csv", INVOICES_CSV, "text/csv")},
    )
    second = await api_client.post(
        "/api/v1/import/invoices",
        headers=tenant_header(tenants["a"]),
        files={"file": ("invoices.csv", INVOICES_CSV, "text/csv")},
    )
    assert first.json()["imported_rows"] == 3
    assert second.json()["imported_rows"] == 0  # nothing new — row-level idempotency
    assert second.json()["total_rows"] == 3
    assert await _count(api_app, Invoice, tenants["a"]) == 3  # no duplicates
    # Every upload audits its own batch row (full history preserved).
    async with api_app.state.session_factory() as session:
        batches = (
            await session.scalars(
                select(ImportBatch).where(ImportBatch.tenant_id == tenants["a"])
            )
        ).all()
        invoice_batches = [b for b in batches if b.entity_type == "invoice"]
        assert len(invoice_batches) == 2
        # Same file bytes → identical checksum on both audit rows.
        assert len({b.checksum for b in invoice_batches}) == 1
        imported = sorted(b.imported_rows for b in invoice_batches)
        assert imported == [0, 3]  # first upload inserted; second inserted none


async def test_row_errors_collected_without_raw_payloads(api_client, api_app, tenants):
    await _seed_companies(api_client, tenants["a"])
    resp = await api_client.post(
        "/api/v1/import/invoices",
        headers=tenant_header(tenants["a"]),
        files={"file": ("bad.csv", BAD_AMOUNT_CSV, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "completed_with_errors"
    assert body["total_rows"] == 1
    assert body["imported_rows"] == 0
    assert body["rejected_rows"] == 1
    error = body["validation_errors"][0]
    assert error["row"] == 1
    assert error["code"] == "invalid_amount"
    assert "1000.00" not in body["message"] and "1000.00" not in error["message"]
    # Batch persisted the sanitized summary only.
    async with api_app.state.session_factory() as session:
        batch = (
            await session.scalars(
                select(ImportBatch).where(
                    ImportBatch.tenant_id == tenants["a"],
                    ImportBatch.filename == "bad.csv",
                )
            )
        ).first()
        assert batch.rejected_rows == 1
        assert batch.error_summary[0]["code"] == "invalid_amount"


async def test_rejects_unknown_company_row(api_client, tenants):
    resp = await api_client.post(
        "/api/v1/import/invoices",
        headers=tenant_header(tenants["a"]),
        files={"file": ("invoices.csv", INVOICES_CSV, "text/csv")},
    )
    # No companies seeded → every row references an unknown company.
    assert resp.status_code == 200
    assert resp.json()["rejected_rows"] == 3
    assert resp.json()["validation_errors"][0]["code"] == "unknown_company"


async def test_rejects_wrong_headers(api_client, tenants):
    resp = await api_client.post(
        "/api/v1/import/companies",
        headers=tenant_header(tenants["a"]),
        files={"file": ("weird.csv", b"foo,bar\n1,2\n", "text/csv")},
    )
    assert resp.status_code == 400
    assert "στήλ" in resp.json()["detail"]


async def test_rejects_non_csv_upload(api_client, tenants):
    resp = await api_client.post(
        "/api/v1/import/companies",
        headers=tenant_header(tenants["a"]),
        files={"file": ("data.txt", b"anything", "text/plain")},
    )
    assert resp.status_code == 400
    assert "CSV" in resp.json()["detail"]


# ------------------------------------------------------------------ tenant safety


async def test_tenant_b_cannot_see_or_mutate_tenant_a(api_client, api_app, tenants):
    await _seed_companies(api_client, tenants["a"])
    # B cannot see A's companies.
    list_b = await api_client.get(
        "/api/v1/companies", headers=tenant_header(tenants["b"])
    )
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0
    # B re-imports the same file: its own rows, not A's — and A's data is intact.
    resp = await api_client.post(
        "/api/v1/import/companies",
        headers=tenant_header(tenants["b"]),
        files={"file": ("companies.csv", COMPANIES_CSV, "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["imported_rows"] == 3
    assert await _count(api_app, ClientCompany, tenants["a"]) == 3
    assert await _count(api_app, ClientCompany, tenants["b"]) == 3


async def test_unknown_tenant_identifier_404(api_client):
    headers = {"X-Encomm-Tenant-Id": str(uuid.uuid4())}
    resp = await api_client.get("/api/v1/companies", headers=headers)
    assert resp.status_code == 404


async def test_malformed_tenant_header_400(api_client):
    resp = await api_client.get(
        "/api/v1/companies", headers={"X-Encomm-Tenant-Id": "not-a-uuid"}
    )
    assert resp.status_code == 400


async def test_no_tenant_context_403(api_client, tenants):
    # Test settings have no dev_tenant_id and no header → nothing to resolve.
    resp = await api_client.get("/api/v1/companies")
    assert resp.status_code == 403