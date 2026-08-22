"""Deterministic, explainable risk scoring bands (blueprint §13).

A risk score reflects how much human attention a client file needs given the
available data. It is NEVER a tax-violation declaration.
"""

from __future__ import annotations

from encomm_domain.enums import RiskLevel

MAX_RISK_SCORE = 100

# [(min_inclusive, max_inclusive, level), ...] — must stay exhaustive and
# contiguous over the closed range 0..MAX_RISK_SCORE so every score maps to a level.
_RISK_BANDS: tuple[tuple[int, int, RiskLevel], ...] = (
    (0, 29, RiskLevel.HEALTHY),
    (30, 49, RiskLevel.ATTENTION),
    (50, 74, RiskLevel.HIGH),
    (75, MAX_RISK_SCORE, RiskLevel.CRITICAL),
)


def risk_level_for_score(score: int | float) -> RiskLevel:
    """Map a clamped risk score to its RiskLevel.

    The score is clamped to [0, MAX_RISK_SCORE] defensively; an out-of-band
    value is a programming error and raises rather than silently rounding.
    """
    clamped = max(0, min(int(score), MAX_RISK_SCORE))
    for low, high, level in _RISK_BANDS:
        if low <= clamped <= high:
            return level
    raise ValueError(f"risk score {clamped!r} does not fall in any band")