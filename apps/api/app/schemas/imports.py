"""Import API schemas.

Field names are English (API contract); `message` values are safe to surface
to the Greek UI. Validation errors never carry raw row payloads — only the
row index, a stable English code and a Greek explanation.
"""

from __future__ import annotations

from encomm_domain.enums import ImportBatchStatus
from pydantic import BaseModel, Field


class RowValidationError(BaseModel):
    """A single rejected row: 1-based data-row index, machine code, Greek message."""

    row: int = Field(..., description="1-based index of the CSV data row (header excluded)")
    code: str = Field(..., description="Stable English error token, e.g. invalid_amount")
    message: str = Field(..., description="Greek message safe for the web UI")


class ImportBatchResult(BaseModel):
    """Structured result of one CSV ingestion run."""

    batch_id: str
    status: ImportBatchStatus
    total_rows: int
    imported_rows: int
    rejected_rows: int
    validation_errors: list[RowValidationError] = Field(default_factory=list)
    message: str = Field(..., description="Greek summary message")