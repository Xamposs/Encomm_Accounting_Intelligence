"""Domain-level guarantees (packages/domain): roles, risk bands, conventions."""

from __future__ import annotations

from encomm_domain.conventions import (
    DEFAULT_CURRENCY,
    DEFAULT_LOCALE,
    DEFAULT_TIMEZONE,
    STORAGE_TIMEZONE,
    utc_now,
)
from encomm_domain.enums import RiskLevel, UserRole
from encomm_domain.risk import MAX_RISK_SCORE, risk_level_for_score


def test_required_role_values_are_exact() -> None:
    values = {role.value for role in UserRole}
    assert values == {
        "owner",
        "manager",
        "accountant",
        "reviewer",
        "viewer",
        "system",
    }


def test_risk_bands_cover_every_score() -> None:
    assert risk_level_for_score(0) == RiskLevel.HEALTHY
    assert risk_level_for_score(29) == RiskLevel.HEALTHY
    assert risk_level_for_score(30) == RiskLevel.ATTENTION
    assert risk_level_for_score(49) == RiskLevel.ATTENTION
    assert risk_level_for_score(50) == RiskLevel.HIGH
    assert risk_level_for_score(74) == RiskLevel.HIGH
    assert risk_level_for_score(75) == RiskLevel.CRITICAL
    assert risk_level_for_score(MAX_RISK_SCORE) == RiskLevel.CRITICAL


def test_risk_level_clamps_out_of_range_scores() -> None:
    assert risk_level_for_score(-10) == RiskLevel.HEALTHY
    assert risk_level_for_score(500) == RiskLevel.CRITICAL


def test_product_conventions() -> None:
    assert DEFAULT_LOCALE == "el-GR"
    assert DEFAULT_TIMEZONE == "Europe/Athens"
    assert DEFAULT_CURRENCY == "EUR"
    assert utc_now().tzinfo is STORAGE_TIMEZONE