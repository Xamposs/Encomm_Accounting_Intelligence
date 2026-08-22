"""Health check schemas. Field names are snake_case English; the UI renders
Greek copy from the SDK layer."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

CheckStatus = Literal["ok", "unavailable"]
OverallStatus = Literal["ok", "degraded"]


class LivenessResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


class ServiceCheck(BaseModel):
    name: str
    status: CheckStatus
    latency_ms: float | None = Field(default=None)
    message: str | None = Field(default=None, description="Non-sensitive failure hint.")
    checked_at: datetime


class HealthResponse(BaseModel):
    status: OverallStatus
    version: str
    checks: dict[str, ServiceCheck]