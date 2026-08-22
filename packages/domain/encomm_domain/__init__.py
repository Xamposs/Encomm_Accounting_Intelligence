"""ENCOMM Accounting Intelligence — pure domain layer.

This package holds domain vocabulary that must be shared verbatim by every
layer (storage models, API schemas, rules, risk engine, and future workers).
It deliberately depends on nothing but the Python standard library so it stays
portable and framework-free.
"""

from encomm_domain.conventions import (
    DEFAULT_CURRENCY,
    DEFAULT_LOCALE,
    DEFAULT_TIMEZONE,
    STORAGE_TIMEZONE,
    utc_now,
)
from encomm_domain.enums import (
    CompanyStatus,
    FindingSeverity,
    FindingStatus,
    ReconciliationRunStatus,
    ReconciliationStatus,
    RiskLevel,
    TenantStatus,
    UserRole,
)
from encomm_domain.risk import MAX_RISK_SCORE, risk_level_for_score

__all__ = [
    "CompanyStatus",
    "DEFAULT_CURRENCY",
    "DEFAULT_LOCALE",
    "DEFAULT_TIMEZONE",
    "FindingSeverity",
    "FindingStatus",
    "MAX_RISK_SCORE",
    "ReconciliationRunStatus",
    "ReconciliationStatus",
    "RiskLevel",
    "STORAGE_TIMEZONE",
    "TenantStatus",
    "UserRole",
    "risk_level_for_score",
    "utc_now",
]