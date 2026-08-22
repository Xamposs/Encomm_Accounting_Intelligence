"""Canonical error contract returned by the API.

`code` is a stable English machine token; `message` is safe to surface to a
Greek UI. Error bodies never carry SQL, stack traces, or secrets.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ErrorCode(str, Enum):
    VALIDATION_ERROR = "validation_error"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    UNAUTHORIZED = "unauthorized"
    FORBIDDEN = "forbidden"
    RATE_LIMITED = "rate_limited"
    NOT_IMPLEMENTED = "not_implemented"
    INTERNAL = "internal"


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str
    details: list[str] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail = Field(..., description="Structured, non-sensitive error.")