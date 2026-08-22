"""Product conventions (blueprint §0). UI is Greek, code is English."""

from __future__ import annotations

from datetime import UTC, datetime

# Default locale / display timezone / currency for the product.
DEFAULT_LOCALE = "el-GR"
DEFAULT_TIMEZONE = "Europe/Athens"
DEFAULT_CURRENCY = "EUR"

# All business timestamps are stored in UTC; Europe/Athens is used for display.
STORAGE_TIMEZONE = UTC


def utc_now() -> datetime:
    """Return the current instant as a timezone-aware UTC datetime (storage tz)."""
    return datetime.now(STORAGE_TIMEZONE)