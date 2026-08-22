"""Finding persistence — idempotent create/update via stable fingerprints.

Repeated reconciliation runs never duplicate findings: each applicable finding
is keyed by `sha256(tenant|company|rule|stable-evidence-key)`. Findings whose
fingerprint is no longer applicable and are still open/reviewed are resolved
(stale-finding resolution); reviewed/resolved metadata is preserved whenever
the same finding remains applicable.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from encomm_domain.enums import FindingSeverity, FindingStatus, ReconciliationStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.finding import Finding
from app.rules import RULE_CATALOG

from .engine import MatchDecision

# Decision statuses that materialize as findings (manual_review is a review
# queue item, not a finding — it gets no auto-generated rule).
FINDING_STATUSES = {
    ReconciliationStatus.MISSING_IN_MYDATA: "RECON-001",
    ReconciliationStatus.MISSING_IN_ERP: "RECON-002",
    ReconciliationStatus.AMOUNT_MISMATCH: "RECON-003",
    ReconciliationStatus.VAT_MISMATCH: "VAT-002",
    ReconciliationStatus.CLASSIFICATION_MISMATCH: "CLASS-001",
    ReconciliationStatus.DUPLICATE_SUSPECTED: "DUP-001",
}

_GREEK_TITLES: dict[str, str] = {
    "RECON-001": "Παραστατικό ERP λείπει από το myDATA",
    "RECON-002": "Εγγραφή myDATA λείπει από το ERP",
    "RECON-003": "Απόκλιση ποσού μεταξύ ERP και myDATA",
    "VAT-002": "Απόκλιση ΦΠΑ μεταξύ ERP και myDATA",
    "CLASS-001": "Απόκλιση ταξινόμησης μεταξύ ERP και myDATA",
    "DUP-001": "Υποψία διπλοεγγραφής παραστατικού ERP",
}


@dataclass(frozen=True)
class FindingSpec:
    rule_code: str
    type: str
    severity: FindingSeverity
    title: str
    description: str
    evidence: dict[str, Any]
    confidence: str
    fingerprint: str


def _fingerprint(tenant_id: uuid.UUID, company_id: uuid.UUID, rule_code: str, key: str) -> str:
    payload = f"{tenant_id}|{company_id}|{rule_code}|{key}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:64]


def build_finding_specs(
    tenant_id: uuid.UUID,
    decisions: list[MatchDecision],
) -> list[FindingSpec]:
    """Map applicable decisions to finding specs (pure, Greek UI text)."""
    specs: list[FindingSpec] = []
    for decision in decisions:
        code = FINDING_STATUSES.get(decision.status)
        if code is None or decision.invoice_id is None and code != "RECON-002":
            continue
        rule = RULE_CATALOG[code]
        evidence = dict(decision.evidence)
        if decision.status == ReconciliationStatus.DUPLICATE_SUSPECTED:
            key = str(decision.invoice_id)
            description = (
                f"Το παραστατικό ERP {evidence.get('duplicate_invoice_id', '')} "
                "φέρει MARK που ήδη εκδόθηκε από άλλο παραστατικό του ERP "
                f"(γραμμή παραπομπής {evidence.get('canonical_invoice_id', '')})."
            )
        elif decision.status == ReconciliationStatus.MISSING_IN_ERP:
            key = str(decision.mydata_record_id)
            description = (
                "Η εγγραφή myDATA δεν αντιστοιχεί σε κανένα παραστατικό του "
                "ERP για τον ενοικιαστή."
            )
        elif decision.status == ReconciliationStatus.MISSING_IN_MYDATA:
            key = str(decision.invoice_id)
            description = (
                "Το παραστατικό δεν διαθέτει MARK/UID και δεν βρέθηκε "
                "αντίστοιχη εγγραφή myDATA."
            )
        else:
            key = f"{decision.invoice_id}:{decision.mydata_record_id}"
            if decision.status == ReconciliationStatus.AMOUNT_MISMATCH:
                description = (
                    "Η καθαρή αξία του παραστατικού ERP διαφέρει από την "
                    "αντίστοιχη εγγραφή myDATA πέραν της διαμορφώσιμης ανοχής."
                )
            elif decision.status == ReconciliationStatus.VAT_MISMATCH:
                description = (
                    "Το ΦΠΑ του παραστατικού ERP διαφέρει από την αντίστοιχη "
                    "εγγραφή myDATA πέραν της διαμορφώσιμης ανοχής."
                )
            else:
                description = (
                    "Ο κωδικός ταξινόμησης του παραστατικού ERP διαφέρει από "
                    "την αντίστοιχη εγγραφή myDATA."
                )

        specs.append(
            FindingSpec(
                rule_code=code,
                type=rule.category,
                severity=rule.severity,
                title=_GREEK_TITLES[code],
                description=description,
                evidence=evidence,
                confidence=str(decision.confidence),
                fingerprint=_fingerprint(tenant_id, decision.company_id, code, key),
            )
        )
    return specs


async def sync_findings(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    company_id: uuid.UUID,
    specs: list[FindingSpec],
    rule_ids: dict[str, uuid.UUID],
    detected_at: datetime,
) -> tuple[int, int]:
    """Apply finding specs idempotently; returns (created, updated).

    Deliberately runs even when `specs` is empty: an empty spec list is a
    legitimate outcome of a later reconciliation whose evidence was corrected,
    and the stale open/reviewed findings of THIS company must be resolved then
    (never an early return that keeps them open forever).
    """
    applicable = {spec.fingerprint: spec for spec in specs}

    existing = (
        await db.scalars(
            select(Finding).where(
                Finding.tenant_id == tenant_id,
                Finding.company_id == company_id,
            )
        )
    ).all()

    created = 0
    updated = 0
    for finding in existing:
        if finding.fingerprint in applicable:
            # Same evidence remains applicable — preserve reviewed/resolved
            # metadata exactly as-is; never touch state or timestamps here.
            del applicable[finding.fingerprint]
        elif finding.status != FindingStatus.RESOLVED:
            # Stale open/reviewed finding: evidence no longer exists.
            finding.status = FindingStatus.RESOLVED
            finding.resolved_at = detected_at
            updated += 1

    for spec in applicable.values():
        db.add(
            Finding(
                tenant_id=tenant_id,
                company_id=company_id,
                rule_id=rule_ids[spec.rule_code],
                type=spec.type,
                severity=spec.severity,
                title=spec.title,
                description=spec.description,
                evidence=spec.evidence,
                confidence=spec.confidence,
                status=FindingStatus.OPEN,
                fingerprint=spec.fingerprint,
                detected_at=detected_at,
            )
        )
        created += 1
    return created, updated