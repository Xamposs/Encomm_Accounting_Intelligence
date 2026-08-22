"""Domain enumerations shared by storage, API, and rules.

Values are stable, English identifiers. The Greek UI labels live in the
frontend (packages/sdk and apps/web), never here.
"""

from __future__ import annotations

from enum import Enum


class UserRole(str, Enum):
    """Roles supported by the MVP (blueprint §6)."""

    OWNER = "owner"
    MANAGER = "manager"
    ACCOUNTANT = "accountant"
    REVIEWER = "reviewer"
    VIEWER = "viewer"
    SYSTEM = "system"


class TenantStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class CompanyStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class RiskLevel(str, Enum):
    """Deterministic, explainable risk bands (blueprint §13). Human attention
    only — a score never implies a tax violation."""

    HEALTHY = "healthy"
    ATTENTION = "attention"
    HIGH = "high"
    CRITICAL = "critical"


class ImportBatchStatus(str, Enum):
    """Lifecycle states of one CSV/JSON ingestion batch (blueprint §10)."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class FindingSeverity(str, Enum):
    """Severity of a deterministic finding (blueprint §7/§13)."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FindingStatus(str, Enum):
    """Lifecycle of a finding. `reviewed` keeps the finding active for risk
    scoring until it is `resolved`; stale findings are resolved by the
    reconciliation engine when their evidence no longer exists."""

    OPEN = "open"
    REVIEWED = "reviewed"
    RESOLVED = "resolved"


class ReconciliationRunStatus(str, Enum):
    """Lifecycle of one reconciliation run (blueprint §11)."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ReconciliationStatus(str, Enum):
    """Per-record reconciliation outcome (blueprint §11)."""

    MATCHED = "matched"
    MISSING_IN_MYDATA = "missing_in_mydata"
    MISSING_IN_ERP = "missing_in_erp"
    AMOUNT_MISMATCH = "amount_mismatch"
    VAT_MISMATCH = "vat_mismatch"
    CLASSIFICATION_MISMATCH = "classification_mismatch"
    DUPLICATE_SUSPECTED = "duplicate_suspected"
    MANUAL_REVIEW = "manual_review"


def enum_values(enum_cls: type[Enum]) -> list[str]:
    """SQLAlchemy `values_callable` — store the member `.value` (lowercase
    identifiers) in the database, exactly as the Alembic migrations declare
    their string enums. Without it, SQLAlchemy would persist the member NAME
    (e.g. "HIGH") and diverge from the migration DDL ("high")."""
    return [member.value for member in enum_cls]