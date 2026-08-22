"""Tenant-wide deterministic reconciliation command (Phase 3A Part I / CLI).

Runs the reconciliation engine per company (atomic per company) over the
entire demo tenant, aggregates the counters, and — when the generated manifest
exists — verifies the six intentional discrepancy counts EXACTLY.

Usage (from apps/api, with PostgreSQL up):

    uv run python -m app.reconcile_tenant            # demo tenant, all companies
    uv run python -m app.reconcile_tenant --tenant <uuid>
    uv run python -m app.reconcile_tenant --company <uuid>   # one company
    uv run python -m app.reconcile_tenant --limit 10         # first N companies
    uv run python -m app.reconcile_tenant --manifest <path>  # explicit manifest

The default manifest path (sample-data/generated/manifest.json) is resolved
from this module's location — the command works identically from the repo
root, from apps/api, and (with --manifest) anywhere else.

Counter semantics (documented in README §Phase 3A):
  - `matched`           ERP invoices whose MARK/UID/composite found exactly one
                        myDATA record with no amount/VAT/classification diff
                        (includes the canonical row of each duplicate MARK group).
  - discrepancy statuses map 1:1 to the manifest categories and are never
    double-counted (amount → VAT → classification precedence; duplicate rows
    are never also counted as amount mismatches or missing).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from collections import Counter
from pathlib import Path

from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.session import build_engine
from app.models.company import ClientCompany
from app.models.finding import Finding
from app.services.reconciliation import (
    ReconciliationCache,
    load_reconciliation_cache,
    run_company_reconciliation,
)

MANIFEST_REL = Path("sample-data") / "generated" / "manifest.json"

# manifest category -> reconciliation result status
_MANIFEST_MAP = {
    "missing_in_mydata": "missing_in_mydata",
    "missing_in_erp": "missing_in_erp",
    "amount_difference": "amount_mismatch",
    "vat_difference": "vat_mismatch",
    "classification_difference": "classification_mismatch",
    "suspected_duplicate": "duplicate_suspected",
}

_LEVEL_LABELS = {
    "healthy": "Υγιής",
    "attention": "Προσοχή",
    "high": "Υψηλός",
    "critical": "Κρίσιμος",
}


def _default_manifest_path() -> Path:
    """Stable default manifest location, resolved from THIS module — never from
    the process CWD. The command therefore works identically from the repo
    root, from apps/api, and inside the API Docker image (where sample-data is
    not packaged; there the manifest is simply absent and the comparison is
    skipped unless --manifest is passed)."""
    here = Path(__file__).resolve()
    for parent in (here, *here.parents):
        if (parent / "sample-data").is_dir():
            return parent / MANIFEST_REL
    return here.parents[3] / MANIFEST_REL


async def _demo_tenant_id(session) -> uuid.UUID | None:
    from app.models.tenant import Tenant

    tenant = await session.scalar(select(Tenant).where(Tenant.tax_id == "099000000"))
    return tenant.id if tenant is not None else None


async def _companies(session, tenant_id: uuid.UUID, limit: int | None, only: uuid.UUID | None):
    stmt = (
        select(ClientCompany)
        .where(ClientCompany.tenant_id == tenant_id)
        .order_by(ClientCompany.legal_name, ClientCompany.id)
    )
    if only is not None:
        stmt = stmt.where(ClientCompany.id == only)
    if limit is not None:
        stmt = stmt.limit(limit)
    return (await session.execute(stmt)).scalars().all()


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    from sqlalchemy.ext.asyncio import async_sessionmaker

    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with factory() as session:
        tenant_id = uuid.UUID(args.tenant) if args.tenant else await _demo_tenant_id(session)
        if tenant_id is None:
            print("[reconcile] Δεν βρέθηκε ο ενοικιαστής επίδειξης. Δώστε --tenant.")
            return 1
        cache: ReconciliationCache = await load_reconciliation_cache(session, tenant_id=tenant_id)
        companies = await _companies(
            session, tenant_id, limit=args.limit,
            only=uuid.UUID(args.company) if args.company else None,
        )
        print(f"[reconcile] Ενοικιαστής {tenant_id} · {len(companies)} επιχειρήσεις · "
              f"rule pack {cache.rule_pack_version}")
        print(f"[reconcile] Φόρτωση: {len(cache.erp_rows)} ERP, {len(cache.mydata_rows)} myDATA "
              f"(ανοχή ποσού {cache.amount_tolerance}, ανοχή ΦΠΑ {cache.vat_tolerance})")

    totals: Counter[str] = Counter()
    findings_created = 0
    findings_updated = 0
    risk_counter: Counter[str] = Counter()

    for idx, company in enumerate(companies, start=1):
        async with factory() as session:
            outcome = await run_company_reconciliation(
                session, tenant_id=tenant_id, company_id=company.id, cache=cache
            )
        for key, value in outcome.counters.items():
            totals[key] += value
        findings_created += outcome.findings_created
        findings_updated += outcome.findings_updated
        risk_counter[outcome.risk.level.value] += 1
        if idx % 25 == 0 or idx == len(companies):
            print(f"  … {idx}/{len(companies)} επιχειρήσεις (τρέχοντα findings: "
                  f"νέα {findings_created}, ενημερωμένα {findings_updated})")

    print("\n=== ΑΠΟΤΕΛΕΣΜΑΤΑ ΑΝΤΙΠΑΡΑΒΟΛΗΣ (ενοικιαστής) ===")
    for key in sorted(totals):
        print(f"  {key:26s} {totals[key]:>6}")
    print(f"  findings δημιουργήθηκαν: {findings_created} · ενημερώθηκαν: {findings_updated}")

    print("\n=== ΚΑΤΑΝΟΜΗ ΚΙΝΔΥΝΟΥ ===")
    for level in ("healthy", "attention", "high", "critical"):
        print(f"  {_LEVEL_LABELS[level]:12s} {risk_counter.get(level, 0):>6}")

    # Findings per rule AND per severity, both reported from the same real rows.
    async with factory() as session:
        rule_rows = (
            await session.execute(
                select(Finding.rule_id, Finding.severity, func.count())
                .where(Finding.tenant_id == tenant_id)
                .group_by(Finding.rule_id, Finding.severity)
            )
        ).all()
        from app.models.rule import Rule

        rules = {r.id: r for r in (await session.scalars(select(Rule))).all()}
        by_rule: Counter[str] = Counter()
        by_severity: Counter[str] = Counter()
        for rule_id, severity, count in rule_rows:
            code = rules[rule_id].code if rule_id in rules else str(rule_id)
            by_rule[code] += count
            by_severity[severity.value if hasattr(severity, "value") else str(severity)] += count

        print("\n=== ΕΥΡΗΜΑΤΑ ΑΝΑ ΚΑΝΟΝΑ ===")
        for code, count in sorted(by_rule.items()):
            print(f"  {code:16s} {count:>6}")
        print("\n=== ΕΥΡΗΜΑΤΑ ΑΝΑ ΣΟΒΑΡΟΤΗΤΑ ===")
        for severity in ("critical", "high", "medium", "low"):
            print(f"  {severity:12s} {by_severity.get(severity, 0):>6}")
        print(f"  Σύνολο ευρημάτων      {sum(by_rule.values()):>6}")

    # ---- manifest comparison ----
    manifest_path = Path(args.manifest).resolve() if args.manifest else _default_manifest_path()
    if manifest_path.exists():
        with manifest_path.open(encoding="utf-8") as handle:
            manifest = json.load(handle)
        expected = manifest["discrepancies"]
        print("\n=== ΣΥΓΚΡΙΣΗ ΜΕ MANIFEST ===")
        ok = True
        for manifest_key, status_key in _MANIFEST_MAP.items():
            want = expected[manifest_key]
            got = totals.get(status_key, 0)
            match = "✅" if want == got else "❌"
            if want != got:
                ok = False
            print(f"  {manifest_key:26s} expect {want:>4} got {got:>4} {match}")
        print("ΑΠΟΤΕΛΕΣΜΑ:", "ΠΛΗΡΗΣ ΑΝΤΙΣΤΟΙΧΙΑ ✅" if ok else "ΑΣΥΜΦΩΝΙΑ ❌")
    else:
        print(f"\n[reconcile] Manifest δεν βρέθηκε στο {manifest_path} — παράβλεψη σύγκρισης.")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Αντιπαραβολή ERP ↔ myDATA για όλο τον ενοικιαστή."
    )
    parser.add_argument("--tenant", type=str, default=None)
    parser.add_argument("--company", type=str, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--manifest",
        type=str,
        default=None,
        metavar="PATH",
        help=(
            "ρητή διαδρομή προς το manifest.json για σύγκριση "
            "(προεπιλογή: sample-data/generated/manifest.json στη ρίζα του αποθετηρίου)"
        ),
    )
    return parser


def main() -> None:
    args = _build_parser().parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()