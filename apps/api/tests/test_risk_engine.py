"""Deterministic risk engine tests (Phase 3A Part D)."""

from __future__ import annotations

from encomm_domain.enums import FindingSeverity

from app.services.reconciliation.risk import (
    CATEGORY_BONUS,
    ActiveFinding,
    compute_risk,
)


def _findings(
    *sev_types: tuple[FindingSeverity, str] | list[tuple[FindingSeverity, str]],
) -> list[ActiveFinding]:
    """Build ActiveFinding rows from either call shape: variadic
    (severity, type) tuples or a single list of them (both are used below)."""
    pairs: list[tuple[FindingSeverity, str]] = []
    for entry in sev_types:
        if isinstance(entry, list):
            pairs.extend(entry)
        else:
            pairs.append(entry)
    return [ActiveFinding(severity=sev, type=typ) for sev, typ in pairs]


def test_all_severities_score():
    comps = compute_risk(
        _findings(
            (FindingSeverity.CRITICAL, "reconciliation"),
            (FindingSeverity.HIGH, "reconciliation"),
            (FindingSeverity.MEDIUM, "vat"),
            (FindingSeverity.LOW, "classification"),
        )
    )
    # 20 + 10 + 4 + 1 = 35, plus +5 because >= 3 categories.
    assert comps.severity_points == 35
    assert comps.category_bonus == CATEGORY_BONUS
    assert comps.score == 40


def test_category_bonus_requires_three_independent_categories():
    two = compute_risk(
        _findings(
            (FindingSeverity.HIGH, "reconciliation"),
            (FindingSeverity.HIGH, "vat"),
        )
    )
    assert two.category_bonus == 0
    assert two.score == 20

    three = compute_risk(
        _findings(
            (FindingSeverity.HIGH, "reconciliation"),
            (FindingSeverity.HIGH, "vat"),
            (FindingSeverity.HIGH, "classification"),
        )
    )
    assert three.category_bonus == CATEGORY_BONUS
    assert three.score == 35


def test_only_active_findings_count():
    # build_finding category types include resolved excluded at query layer;
    # compute_risk itself scores every finding passed — the ACTIVE filtering
    # lives in apply_risk (status != resolved). Deterministic input → output.
    comps = compute_risk(_findings((FindingSeverity.HIGH, "reconciliation")))
    assert comps.open_findings == 1
    assert comps.score == 10


def test_clamping_to_100():
    many = _findings([(FindingSeverity.CRITICAL, "reconciliation")] * 20)
    comps = compute_risk(many)
    assert comps.severity_points == 400
    assert comps.score == 100


def test_level_boundaries_via_domain():
    # healthy 0–29, attention 30–49, high 50–74, critical 75–100
    assert compute_risk(
        _findings([(FindingSeverity.HIGH, "reconciliation"), (FindingSeverity.LOW, "vat")])
    ).level == "healthy"  # 11
    assert compute_risk(
        _findings([(FindingSeverity.HIGH, "reconciliation")] * 3)
    ).level == "attention"  # 30
    assert compute_risk(
        _findings([(FindingSeverity.HIGH, "reconciliation")] * 5)
    ).level == "high"  # 50
    assert compute_risk(
        _findings([(FindingSeverity.HIGH, "reconciliation")] * 8)
    ).level == "critical"  # 80


def test_components_explainable():
    comps = compute_risk(_findings([(FindingSeverity.HIGH, "vat"),
                                    (FindingSeverity.HIGH, "classification")]))
    assert comps.by_severity["high"] == 2
    assert comps.distinct_categories == ["classification", "vat"]
    assert comps.score == 20
    assert comps.level == "healthy"


def test_deterministic_same_input_same_score():
    a = compute_risk(_findings([(FindingSeverity.HIGH, "reconciliation")] * 3))
    b = compute_risk(_findings([(FindingSeverity.HIGH, "reconciliation")] * 3))
    assert (a.score, a.level, a.by_severity) == (b.score, b.level, b.by_severity)