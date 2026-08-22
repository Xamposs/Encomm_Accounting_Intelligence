"""Public CSV import entry points — one per blueprint endpoint contract.

Every function is tenant-scoped: `tenant_id` is passed by the caller (the
resolved tenant context), never read from the file or body. Repeated imports
of the same file are idempotent at row level — each upload still audits its
own ImportBatch row (see core.run_import).
"""

from __future__ import annotations

import uuid

from encomm_domain.enums import ImportBatchStatus
from sqlalchemy.ext.asyncio import AsyncSession

from .core import ImportFormatError, ImportResult, run_import
from .row_builders import COMPANY_SPEC, INVOICE_SPEC, MYDATA_SPEC, TRANSACTION_SPEC

__all__ = [
    "ImportFormatError",
    "ImportResult",
    "import_companies_csv",
    "import_invoices_csv",
    "import_mydata_csv",
    "import_transactions_csv",
    "summary_message",
]


def summary_message(result: ImportResult) -> str:
    """Concise Greek summary for the web UI."""
    if result.status in (ImportBatchStatus.COMPLETED, ImportBatchStatus.COMPLETED_WITH_ERRORS):
        if result.rejected_rows:
            return (
                "Η εισαγωγή ολοκληρώθηκε με σφάλματα: "
                f"{result.imported_rows} από {result.total_rows} γραμμές "
                f"εισήχθηκαν, {result.rejected_rows} απορρίφθηκαν."
            )
        return (
            f"Η εισαγωγή ολοκληρώθηκε: {result.imported_rows} από "
            f"{result.total_rows} γραμμές εισήχθηκαν."
        )
    return "Η εισαγωγή απέτυχε."


async def import_companies_csv(
    db: AsyncSession, *, tenant_id: uuid.UUID, filename: str, data: bytes
) -> ImportResult:
    return await run_import(
        db, tenant_id=tenant_id, filename=filename, data=data, spec=COMPANY_SPEC
    )


async def import_invoices_csv(
    db: AsyncSession, *, tenant_id: uuid.UUID, filename: str, data: bytes
) -> ImportResult:
    return await run_import(
        db, tenant_id=tenant_id, filename=filename, data=data, spec=INVOICE_SPEC
    )


async def import_mydata_csv(
    db: AsyncSession, *, tenant_id: uuid.UUID, filename: str, data: bytes
) -> ImportResult:
    return await run_import(
        db, tenant_id=tenant_id, filename=filename, data=data, spec=MYDATA_SPEC
    )


async def import_transactions_csv(
    db: AsyncSession, *, tenant_id: uuid.UUID, filename: str, data: bytes
) -> ImportResult:
    return await run_import(
        db, tenant_id=tenant_id, filename=filename, data=data, spec=TRANSACTION_SPEC
    )