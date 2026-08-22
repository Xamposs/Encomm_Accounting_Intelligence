"""Import pipeline — CSV ingestion core.

Concepts (blueprint §10):
- **ImportBatch** audit rows track every run: source file, SHA-256 checksum,
  outcome counters and sanitized row errors. Every upload creates its own
  batch row (the audit trail keeps a full history); deduplication happens at
  row level.
- **Row checksums**: every accepted row stores the SHA-256 of its normalized
  canonical JSON (change detection / provenance) — full raw payloads are never
  logged and never surface in errors.
- **Idempotency at row level**: rows whose per-tenant unique key already exists
  are skipped; the batch counters reflect only newly inserted rows. Repeating
  the same import inserts nothing new.
- **Tenant safety**: `tenant_id` always comes from the caller (the resolved
  tenant context), never from the CSV; every read and write is tenant-scoped.
"""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from encomm_domain.enums import ImportBatchStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.import_batch import ImportBatch

from .checksum import sha256_hex

# Cap the per-batch error summary persisted on the batch row.
_MAX_ERROR_SUMMARY = 50


class ImportFormatError(Exception):
    """Fatal, file-level problem (wrong headers, empty/undecodable file).

    The message is Greek and safe to surface in the UI.
    """

    def __init__(self, message_greek: str):
        super().__init__(message_greek)
        self.message_greek = message_greek


@dataclass
class RowError:
    row: int
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"row": self.row, "code": self.code, "message": self.message}


@dataclass
class ImportResult:
    batch_id: uuid.UUID | None
    status: ImportBatchStatus
    total_rows: int
    imported_rows: int
    rejected_rows: int
    validation_errors: list[RowError] = field(default_factory=list)


@dataclass(frozen=True)
class CsvImportSpec:
    """One CSV contract: the ORM model, its idempotency key and a row builder.

    `build_row` receives the raw CSV row plus tenant context and returns
    (model_kwargs | None, [RowError, ...]).
    """

    entity_type: str
    source: str
    model: type
    required_columns: frozenset[str]
    # Column forming the per-tenant unique idempotency key (values compared
    # against existing rows). For invoices/transactions: source_external_id;
    # for mydata: mark; for companies: tax_id.
    key_column: str
    build_row: Callable[
        [uuid.UUID, dict[str, uuid.UUID], dict[str, str], int],
        tuple[dict[str, Any] | None, list[RowError]],
    ]


async def _load_companies(db: AsyncSession, tenant_id: uuid.UUID) -> dict[str, uuid.UUID]:
    """Map company external_id → company UUID for the tenant (one query)."""
    from app.models.company import ClientCompany

    stmt = select(ClientCompany.external_id, ClientCompany.id).where(
        ClientCompany.tenant_id == tenant_id,
        ClientCompany.external_id.is_not(None),
    )
    return {row[0]: row[1] for row in (await db.execute(stmt)).all()}


async def _load_existing_keys(
    db: AsyncSession,
    spec: CsvImportSpec,
    tenant_id: uuid.UUID,
    keys: list[str],
) -> set[str]:
    """Existing idempotency keys for this tenant/source and entity."""
    if not keys:
        return set()
    column = getattr(spec.model, spec.key_column)
    stmt = select(column).where(
        spec.model.tenant_id == tenant_id,
        column.in_(keys),
    )
    return {row[0] for row in (await db.execute(stmt)).all()}


async def run_import(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    filename: str,
    data: bytes,
    spec: CsvImportSpec,
) -> ImportResult:
    """Execute one tenant-scoped CSV import; raises ImportFormatError on
    file-level problems."""
    stripped = data.lstrip(b"\xef\xbb\xbf").strip()
    if not stripped:
        raise ImportFormatError("Το αρχείο είναι κενό.")

    checksum = sha256_hex(data)

    # Every upload gets its own audit batch row; deduplication happens at row
    # level via the per-tenant unique keys. `_load_existing_keys` below skips
    # rows already present in the DB regardless of file checksum.
    batch = ImportBatch(
        tenant_id=tenant_id,
        source=spec.source,
        entity_type=spec.entity_type,
        filename=filename,
        checksum=checksum,
        status=ImportBatchStatus.PENDING,
    )
    db.add(batch)
    await db.flush()  # materialize batch.id for row-level import_batch_id

    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        batch.status = ImportBatchStatus.FAILED
        await db.commit()
        raise ImportFormatError(
            "Το αρχείο δεν είναι έγκυρο κείμενο UTF-8."
        ) from None

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        batch.status = ImportBatchStatus.FAILED
        await db.commit()
        raise ImportFormatError("Το αρχείο δεν περιέχει επικεφαλίδες στηλών.")

    missing = sorted(spec.required_columns - set(reader.fieldnames))
    if missing:
        batch.status = ImportBatchStatus.FAILED
        await db.commit()
        raise ImportFormatError(
            "Το αρχείο δεν περιέχει τις απαραίτητες στήλες: "
            + ", ".join(missing)
            + "."
        )

    batch.status = ImportBatchStatus.PROCESSING
    await db.flush()

    company_lookup = await _load_companies(db, tenant_id)

    total_rows = 0
    rejected = 0
    validation_errors: list[RowError] = []
    candidate_rows: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for row_idx, raw in enumerate(reader, start=1):
        total_rows += 1
        values, errors = spec.build_row(tenant_id, company_lookup, raw, row_idx)
        if errors:
            rejected += 1
            validation_errors.extend(errors)
            continue
        if values is None:  # pragma: no cover - defensive
            continue
        key = values.get(spec.key_column)
        if key is not None:
            if key in seen_keys:
                continue  # duplicate within the same file
            seen_keys.add(key)
        candidate_rows.append(values)

    # ---- row-level idempotency: skip keys already present in the DB ----
    keys = [v[spec.key_column] for v in candidate_rows if v.get(spec.key_column)]
    existing_keys = await _load_existing_keys(db, spec, tenant_id, keys)

    imported = 0
    for values in candidate_rows:
        if values.get(spec.key_column) in existing_keys:
            continue
        values = dict(values)
        # Ingestion-metadata carriers (Invoice/MyDataRecord/Transaction) link
        # their row to the batch; the shared ClientCompany table has no such
        # column, so only attach when the model supports it.
        if hasattr(spec.model, "import_batch_id"):
            values["import_batch_id"] = batch.id
        db.add(spec.model(**values))
        imported += 1

    batch.total_rows = total_rows
    batch.imported_rows = imported
    batch.rejected_rows = rejected
    batch.error_summary = [e.to_dict() for e in validation_errors[:_MAX_ERROR_SUMMARY]]
    batch.status = (
        ImportBatchStatus.COMPLETED
        if rejected == 0
        else ImportBatchStatus.COMPLETED_WITH_ERRORS
    )
    batch.completed_at = datetime.now(UTC)
    await db.commit()

    return ImportResult(
        batch_id=batch.id,
        status=batch.status,
        total_rows=total_rows,
        imported_rows=imported,
        rejected_rows=rejected,
        validation_errors=validation_errors,
    )