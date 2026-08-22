"""Blueprinted import endpoints (multipart CSV uploads).

Tenant resolution: `get_tenant_context` (development demo; fails closed in
production). The tenant is NEVER read from the uploaded file or the form.
All user-facing messages are Greek.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.deps import DbSession, TenantContext, get_tenant_context
from app.schemas.imports import ImportBatchResult, RowValidationError
from app.services.imports import (
    ImportFormatError,
    import_companies_csv,
    import_invoices_csv,
    import_mydata_csv,
    import_transactions_csv,
    summary_message,
)

logger = logging.getLogger("encomm.imports")
router = APIRouter(tags=["imports"])

_MAX_CSV_BYTES = 50 * 1024 * 1024  # 50 MB dev cap — generous for 20k-row demo files.

Upload = Annotated[UploadFile, File()]
TenantDeps = Annotated[TenantContext, Depends(get_tenant_context)]


def _safe_upload(file: UploadFile) -> tuple[str, bytes]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Το αρχείο πρέπει να είναι τύπου CSV.")
    filename = Path(file.filename).name  # strip any client-supplied path
    data = file.file.read() if hasattr(file.file, "read") else b""
    if len(data) > _MAX_CSV_BYTES:
        raise HTTPException(
            status_code=413, detail="Το αρχείο υπερβαίνει το μέγιστο επιτρεπόμενο μέγεθος."
        )
    return filename, data


def _to_result(result) -> ImportBatchResult:
    return ImportBatchResult(
        batch_id=str(result.batch_id),
        status=result.status,
        total_rows=result.total_rows,
        imported_rows=result.imported_rows,
        rejected_rows=result.rejected_rows,
        validation_errors=[
            RowValidationError(row=e.row, code=e.code, message=e.message)
            for e in result.validation_errors
        ],
        message=summary_message(result),
    )


@router.post("/import/companies", response_model=ImportBatchResult)
async def upload_companies(
    file: Upload,
    db: DbSession,
    tenant: TenantDeps,
) -> ImportBatchResult:
    filename, data = _safe_upload(file)
    try:
        result = await import_companies_csv(
            db, tenant_id=tenant.tenant_id, filename=filename, data=data
        )
    except ImportFormatError as exc:
        raise HTTPException(status_code=400, detail=exc.message_greek) from None
    return _to_result(result)


@router.post("/import/invoices", response_model=ImportBatchResult)
async def upload_invoices(
    file: Upload,
    db: DbSession,
    tenant: TenantDeps,
) -> ImportBatchResult:
    filename, data = _safe_upload(file)
    try:
        result = await import_invoices_csv(
            db, tenant_id=tenant.tenant_id, filename=filename, data=data
        )
    except ImportFormatError as exc:
        raise HTTPException(status_code=400, detail=exc.message_greek) from None
    return _to_result(result)


@router.post("/import/mydata", response_model=ImportBatchResult)
async def upload_mydata(
    file: Upload,
    db: DbSession,
    tenant: TenantDeps,
) -> ImportBatchResult:
    filename, data = _safe_upload(file)
    try:
        result = await import_mydata_csv(
            db, tenant_id=tenant.tenant_id, filename=filename, data=data
        )
    except ImportFormatError as exc:
        raise HTTPException(status_code=400, detail=exc.message_greek) from None
    return _to_result(result)


@router.post("/import/transactions", response_model=ImportBatchResult)
async def upload_transactions(
    file: Upload,
    db: DbSession,
    tenant: TenantDeps,
) -> ImportBatchResult:
    filename, data = _safe_upload(file)
    try:
        result = await import_transactions_csv(
            db, tenant_id=tenant.tenant_id, filename=filename, data=data
        )
    except ImportFormatError as exc:
        raise HTTPException(status_code=400, detail=exc.message_greek) from None
    return _to_result(result)