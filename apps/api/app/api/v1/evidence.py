"""Evidence endpoints — drill down from a finding to the real ERP invoice or
myDATA record (blueprint §19/§21). Tenant-scoped: another tenant's record is
indistinguishable from a missing one (404)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.api.deps import DbSession, TenantContext, get_tenant_context
from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.schemas.evidence import InvoiceDetail, MyDataRecordDetail

router = APIRouter(prefix="", tags=["evidence"])


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetail)
async def get_invoice_evidence(
    invoice_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
) -> InvoiceDetail:
    invoice = await db.scalar(
        select(Invoice).where(
            Invoice.id == invoice_id, Invoice.tenant_id == tenant.tenant_id
        )
    )
    if invoice is None:
        raise HTTPException(status_code=404, detail="Το παραστατικό δεν βρέθηκε.")
    return InvoiceDetail.model_validate(invoice)


@router.get("/mydata-records/{record_id}", response_model=MyDataRecordDetail)
async def get_mydata_evidence(
    record_id: uuid.UUID,
    db: DbSession,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
) -> MyDataRecordDetail:
    record = await db.scalar(
        select(MyDataRecord).where(
            MyDataRecord.id == record_id,
            MyDataRecord.tenant_id == tenant.tenant_id,
        )
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Η εγγραφή myDATA δεν βρέθηκε.")
    return MyDataRecordDetail.model_validate(record)