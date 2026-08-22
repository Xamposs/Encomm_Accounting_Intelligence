"""Structured JSON logging.

Log lines carry metadata (timestamp, level, logger, message) plus explicit
`extra_*` attributes — never request bodies, query strings, passwords, or
business payloads. Sensitive data must not be passed to log calls.
"""

from __future__ import annotations

import logging
import sys
from datetime import UTC, datetime
from typing import Any

# Attributes that are part of the stdlib LogRecord interface and should not
# be re-emitted into the JSON payload.
_STANDARD_RECORD_KEYS = frozenset(
    "args asctime created exc_info exc_text filename funcName levelname levelno "
    "lineno module msecs msg name pathname process processName relativeCreated "
    "stack_info thread threadName taskName message".split()
)


class JsonFormatter(logging.Formatter):
    """Render every record as a single JSON object on stdout."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        for key, value in record.__dict__.items():
            if key not in _STANDARD_RECORD_KEYS and not key.startswith("_"):
                payload[key] = value
        return self._render(payload)

    @staticmethod
    def _render(payload: dict[str, Any]) -> str:
        import json

        return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(level: str = "info") -> None:
    """Configure the root logger once with a single JSON stdout handler."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    for handler in root.handlers:
        if getattr(handler, "_encomm_json", False):
            return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler._encomm_json = True  # type: ignore[attr-defined]
    root.addHandler(handler)