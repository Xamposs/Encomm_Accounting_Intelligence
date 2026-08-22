"""Deterministic, explainable risk scoring (blueprint §13, Phase 3A Part D).

The score reflects REQUIRED HUMAN ATTENTION — never a tax violation. Only
active findings (status != resolved) affect it. Re-running with unchanged
evidence produces the identical score. A RiskEvent is persisted ONLY when the
calculated score or level changes.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from encomm_domain.enums import FindingSeverity, FindingStatus, RiskLevel
from encomm_domain.risk import MAX_RISK_SCORE, risk_level_for_score

SEVERITY_POINTS: dict[FindingSeverity, int] = {
    FindingSeverity.CRITICAL: 20,
    FindingSeverity.HIGH: 10,
    FindingSeverity.MEDIUM: 4,
    FindingSeverity.LOW: 1,
}

# Bonus when >= 3 independent open finding categories are present.
CATEGORY_BONUS = 5
CATEGORY_BONUS_THRESHOLD = 3


@dataclass(frozen=True)
class RiskComponents:
    """The explainable breakdown behind a score (persisted in RiskEvent)."""

    by_severity: dict[str, int]
    severity_points: int
    open_findings: int
    distinct_categories: list[str]
    category_bonus: int
    score: int
    level: str


@dataclass
class ActiveFinding:
    severity: FindingSeverity
    type: str


def compute_risk(active_findings: list[ActiveFinding]) -> RiskComponents:
    """Pure scoring over active findings — deterministic, clamps 0..100."""
    by_severity: dict[str, int] = {s.value: 0 for s in FindingSeverity}
    categories: set[str] = set()
    for finding in active_findings:
        by_severity[finding.severity.value] += 1
        categories.add(finding.type)

    severity_points = sum(
        SEVERITY_POINTS[finding.severity] for finding in active_findings
    )
    distinct = sorted(categories)
    category_bonus = (
        CATEGORY_BONUS if len(distinct) >= CATEGORY_BONUS_THRESHOLD else 0
    )
    raw = severity_points + category_bonus
    score = max(0, min(MAX_RISK_SCORE, raw))
    level = risk_level_for_score(score)
    return RiskComponents(
        by_severity=by_severity,
        severity_points=severity_points,
        open_findings=len(active_findings),
        distinct_categories=distinct,
        category_bonus=category_bonus,
        score=score,
        level=level.value,
    )


@dataclass
class RiskOutcome:
    """Result of applying computed risk to a company row."""

    score: int
    level: RiskLevel
    components: RiskComponents
    previous_score: int | None
    previous_level: str | None
    event_created: bool


async def apply_risk(
    db,
    *,
    tenant_id: uuid.UUID,
    company_id: uuid.UUID,
    detected_at: datetime,
    source: str = "risk_engine",
) -> RiskOutcome:
    """Query active findings, compute the score, update ClientCompany, and
    persist a RiskEvent only when score or level changes."""
    from sqlalchemy import select

    from app.models.company import ClientCompany
    from app.models.finding import Finding
    from app.models.risk import RiskEvent

    rows = (
        await db.execute(
            select(Finding.severity, Finding.type).where(
                Finding.tenant_id == tenant_id,
                Finding.company_id == company_id,
                Finding.status != FindingStatus.RESOLVED,
            )
        )
    ).all()
    active = [ActiveFinding(severity=sev, type=typ) for sev, typ in rows]
    components = compute_risk(active)

    company = await db.get(ClientCompany, company_id)
    if company is None:  # defensive; callers resolve the company first
        raise ValueError(f"unknown company {company_id}")

    previous_score = company.risk_score
    previous_level = (
        company.risk_level.value if company.risk_level is not None else None
    )
    new_level = RiskLevel(components.level)

    score_changed = components.score != previous_score
    level_changed = components.level != previous_level

    company.risk_score = components.score
    company.risk_level = new_level

    event_created = False
    if score_changed or level_changed:
        event_type = "score_changed" if score_changed else "level_changed"
        db.add(
            RiskEvent(
                tenant_id=tenant_id,
                company_id=company_id,
                event_type=event_type,
                previous_score=previous_score,
                new_score=components.score,
                payload=_payload_dict(components),
                source=source,
                detected_at=detected_at,
            )
        )
        event_created = True

    return RiskOutcome(
        score=components.score,
        level=new_level,
        components=components,
        previous_score=previous_score,
        previous_level=previous_level,
        event_created=event_created,
    )


def _payload_dict(components: RiskComponents) -> dict[str, Any]:
    return {
        "by_severity": components.by_severity,
        "severity_points": components.severity_points,
        "open_findings": components.open_findings,
        "distinct_categories": components.distinct_categories,
        "category_bonus": components.category_bonus,
        "score": components.score,
        "level": components.level,
        "bands": {
            "healthy": [0, 29],
            "attention": [30, 49],
            "high": [50, 74],
            "critical": [75, 100],
        },
    }