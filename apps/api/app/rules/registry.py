"""Versioned, deterministic rule registry (blueprint §12, Phase 3A).

The rule *logic* is implemented here in Python; the `rules` database table
stores immutable versioned metadata + JSON configuration only. Arbitrary
expressions stored in the database are never evaluated — the catalog above is
the single source of truth for behaviour, and the reconciliation engine maps
`Rule.code` → this registry at runtime.

Tolerances are versioned rule configuration (decimal strings), JSON-safe, and
converted to Decimal by the helpers below. Defaults are strict (0.00) so the
known one-cent test discrepancies are detected exactly.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from encomm_domain.enums import FindingSeverity
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rule import Rule

# Current deterministic rule pack (bumped whenever a rule's behaviour changes).
RULE_PACK_VERSION = "1"

DEFAULT_AMOUNT_TOLERANCE = Decimal("0.00")
DEFAULT_VAT_TOLERANCE = Decimal("0.00")


@dataclass(frozen=True)
class RuleSpec:
    """Immutable definition of one versioned rule."""

    code: str
    name: str
    description: str
    category: str
    severity: FindingSeverity
    config: dict[str, Any] = field(default_factory=dict)
    version: int = 1


RULE_CATALOG: dict[str, RuleSpec] = {
    "RECON-001": RuleSpec(
        code="RECON-001",
        name="ERP invoice missing from myDATA",
        description=(
            "Παραστατικό υπάρχει στο ERP αλλά δεν βρέθηκε αντίστοιχη εγγραφή "
            "myDATA (χωρίς MARK/UID ή χωρίς ταίριασμα)."
        ),
        category="reconciliation",
        severity=FindingSeverity.HIGH,
    ),
    "RECON-002": RuleSpec(
        code="RECON-002",
        name="myDATA record missing from ERP",
        description=(
            "Εγγραφή myDATA υπάρχει στην ΑΑΔΕ αλλά δεν βρέθηκε αντίστοιχο "
            "παραστατικό στο ERP."
        ),
        category="reconciliation",
        severity=FindingSeverity.HIGH,
    ),
    "RECON-003": RuleSpec(
        code="RECON-003",
        name="Monetary amount mismatch",
        description=(
            "Το παραστατικό ERP και η εγγραφή myDATA ταιριάζουν, αλλά "
            "η καθαρή αξία διαφέρει πέραν της διαμορφώσιμης ανοχής."
        ),
        category="reconciliation",
        severity=FindingSeverity.HIGH,
        config={"amount_tolerance": "0.00"},
    ),
    "VAT-002": RuleSpec(
        code="VAT-002",
        name="VAT mismatch",
        description=(
            "Το παραστατικό ERP και η εγγραφή myDATA έχουν ίδια καθαρή αξία, "
            "αλλά διαφορετικό ΦΠΑ πέραν της διαμορφώσιμης ανοχής."
        ),
        category="vat",
        severity=FindingSeverity.HIGH,
        config={"vat_tolerance": "0.00"},
    ),
    "CLASS-001": RuleSpec(
        code="CLASS-001",
        name="Classification mismatch",
        description=(
            "Το παραστατικό ERP και η εγγραφή myDATA έχουν ίδια ποσά αλλά "
            "διαφορετικό κωδικό ταξινόμησης."
        ),
        category="classification",
        severity=FindingSeverity.MEDIUM,
    ),
    "DUP-001": RuleSpec(
        code="DUP-001",
        name="Suspected duplicate ERP invoice",
        description=(
            "Το ίδιο MARK/UID εμφανίζεται σε περισσότερα από ένα παραστατικά "
            "του ERP εντός του ενοικιαστή."
        ),
        category="duplicate",
        severity=FindingSeverity.HIGH,
    ),
}


def resolver_defaults(config: dict[str, Any] | None) -> dict[str, Decimal]:
    """Resolve versioned amount/VAT tolerances from rule config (Decimal)."""
    cfg = config or {}
    return {
        "amount_tolerance": _as_decimal(
            cfg.get("amount_tolerance"), DEFAULT_AMOUNT_TOLERANCE
        ),
        "vat_tolerance": _as_decimal(cfg.get("vat_tolerance"), DEFAULT_VAT_TOLERANCE),
    }


def _as_decimal(value: Any, default: Decimal) -> Decimal:
    if value is None or value == "":
        return default
    return Decimal(str(value))


async def ensure_rules(
    session: AsyncSession,
    *,
    effective_from: date = date(2026, 1, 1),
) -> dict[str, uuid.UUID]:
    """Idempotently ensure the initial rule pack exists; returns code → rule id.

    Called at the start of every reconciliation run so hermetic tests and any
    environment (SQLite in-memory, pre-migration DBs) have a valid pack without
    depending on Alembic having run.
    """
    existing = {
        (r.code, r.version): r.id for r in (await session.scalars(select(Rule))).all()
    }
    result: dict[str, uuid.UUID] = {}
    for spec in RULE_CATALOG.values():
        key = (spec.code, spec.version)
        if key in existing:
            result[spec.code] = existing[key]
            continue
        rule = Rule(
            code=spec.code,
            name=spec.name,
            description=spec.description,
            category=spec.category,
            severity=spec.severity,
            enabled=True,
            version=spec.version,
            effective_from=effective_from,
            effective_to=None,
            config=spec.config,
        )
        session.add(rule)
        await session.flush()
        result[spec.code] = rule.id
    return result