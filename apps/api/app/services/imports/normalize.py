"""Field-level normalization for CSV ingestion.

Rules:
- money is parsed to exact `Decimal` (never float),
- dates accept ISO (`YYYY-MM-DD`) and Greek-style (`DD/MM/YYYY`),
- timestamps become timezone-aware UTC instants,
- empty/`null`/`n/a` cells become `None`,
- every failure raises `NormalizationError` with a stable English `code` and
  a Greek `message` safe for the UI.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any

_EMPTY_VALUES = {"", "null", "none", "na", "n/a", "-"}


class NormalizationError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def clean_text(value: Any, *, max_len: int | None = None) -> str | None:
    """Trim and normalize an optional CSV cell to None-or-string."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in _EMPTY_VALUES:
        return None
    if max_len is not None:
        text = text[:max_len]
    return text


def require_text(value: Any, column_label: str, *, max_len: int) -> str:
    text = clean_text(value, max_len=max_len)
    if text is None:
        raise NormalizationError(
            "missing_required",
            f"Η στήλη «{column_label}» είναι υποχρεωτική.",
        )
    return text


def parse_decimal(
    value: Any,
    column_label: str,
    *,
    required: bool = True,
    min_value: Decimal | None = None,
) -> Decimal | None:
    """Parse a monetary/amount cell. Accepts ',' or '.' decimal separators."""
    text = clean_text(value)
    if text is None:
        if required:
            raise NormalizationError(
                "missing_required",
                f"Η στήλη «{column_label}» είναι υποχρεωτική.",
            )
        return None
    normalized = text.replace(",", ".")
    normalized = normalized.replace("€", "").replace("EUR", "").strip()
    if not re.fullmatch(r"-?\d+(\.\d+)?", normalized):
        raise NormalizationError(
            "invalid_amount",
            f"Μη έγκυρη τιμή ποσού στη στήλη «{column_label}».",
        )
    try:
        amount = Decimal(normalized)
    except InvalidOperation:
        raise NormalizationError(
            "invalid_amount",
            f"Μη έγκυρη τιμή ποσού στη στήλη «{column_label}».",
        ) from None
    if min_value is not None and amount < min_value:
        raise NormalizationError(
            "invalid_amount",
            f"Η τιμή στη στήλη «{column_label}» δεν μπορεί να είναι αρνητική.",
        )
    return amount


def parse_date(value: Any, column_label: str) -> date:
    text = clean_text(value)
    if text is None:
        raise NormalizationError(
            "missing_required",
            f"Η στήλη «{column_label}» είναι υποχρεωτική.",
        )
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise NormalizationError(
        "invalid_date",
        f"Μη έγκυρη ημερομηνία στη στήλη «{column_label}» (αναμενόμενη μορφή YYYY-MM-DD).",
    )


def parse_tz_datetime(value: Any, column_label: str) -> datetime:
    """Parse an ERP transaction timestamp into a UTC-aware datetime.

    Accepts full ISO-8601 instants or a bare date (interpreted as UTC midnight
    so the column stays timezone-aware — storage rule: UTC everywhere).
    """
    text = clean_text(value)
    if text is None:
        raise NormalizationError(
            "missing_required",
            f"Η στήλη «{column_label}» είναι υποχρεωτική.",
        )
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.combine(datetime.strptime(text, "%Y-%m-%d").date(), time.min)
        except ValueError:
            parsed = None
    if parsed is None:
        raise NormalizationError(
            "invalid_datetime",
            f"Μη έγκυρη ημερομηνία/ώρα στη στήλη «{column_label}».",
        )
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_enum(value: Any, column_label: str, allowed: set[str], default: str) -> str:
    text = clean_text(value)
    if text is None:
        return default
    if text not in allowed:
        raise NormalizationError(
            "invalid_status",
            f"Μη έγκυρη τιμή στη στήλη «{column_label}»: «{text}».",
        )
    return text