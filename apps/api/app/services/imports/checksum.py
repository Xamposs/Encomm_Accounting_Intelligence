"""Checksums for import pipeline (blueprint §10).

- `sha256_hex` — whole-file digest (ImportBatch.checksum).
- `row_checksum` — per-row digest over the *normalized* values in canonical
  JSON form, so identical source data always yields the identical digest and
  a changed amount/date is detectable without reading the raw payload.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def row_checksum(values: dict[str, Any]) -> str:
    canonical = json.dumps(
        values,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,  # Decimal / date / UUID → stable string form
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()