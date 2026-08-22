"""Safe risk-baseline normalization command (Phase 3A, Part A).

Resets the DERIVED risk fields of ClientCompany rows to their neutral baseline
so that, before the first reconciliation, every company reports
risk_score = 0 / risk_level = healthy / audit_readiness_score = NULL.

This is NON-destructive: it never deletes rows, never touches invoices, myDATA,
transactions, runs, findings or risk events. It is intended to be run once
against demo companies seeded before the risk engine existed (whose synthetic
CSV carried placeholder risk values). After the deterministic reconciliation +
risk engines run, these fields are owned exclusively by the engine and should
never be re-seeded.

Usage (from apps/api, with PostgreSQL up):

    uv run python -m app.reset_risk_baseline                 # whole tenant
    uv run python -m app.reset_risk_baseline --tenant <uuid> # one tenant
    uv run python -m app.reset_risk_baseline --company <uuid># one company

Run BEFORE the first reconciliation of a demo dataset that still carries
placeholder risk values (see README §Phase 3A).
"""

from __future__ import annotations

import argparse
import asyncio
import uuid

from sqlalchemy import select, update

from app.core.config import get_settings
from app.db.session import build_engine
from app.models.company import ClientCompany

DEMO_TENANT_TAX_ID = "099000000"


async def _demo_tenant_id(session) -> uuid.UUID | None:
    from app.models.tenant import Tenant

    tenant = await session.scalar(
        select(Tenant).where(Tenant.tax_id == DEMO_TENANT_TAX_ID)
    )
    return tenant.id if tenant is not None else None


async def reset_baseline(*, tenant_id: uuid.UUID | None, company_id: uuid.UUID | None) -> int:
    """Normalize derived risk fields; returns the number of companies updated."""
    settings = get_settings()
    engine = build_engine(settings.database_url)
    try:
        from sqlalchemy.ext.asyncio import async_sessionmaker

        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            target = tenant_id
            if target is None and company_id is None:
                target = await _demo_tenant_id(session)
                if target is None:
                    print("[reset-risk] Δεν βρέθηκε ο ενοικιαστής επίδειξης "
                          "(ΑΦΜ 099000000). Δώστε --tenant.")
                    return 0

            conditions = [ClientCompany.risk_level.is_not(None)]
            if company_id is not None:
                conditions.append(ClientCompany.id == company_id)
            else:
                conditions.append(ClientCompany.tenant_id == target)

            stmt = (
                update(ClientCompany)
                .where(*conditions)
                .values(
                    risk_score=0,
                    risk_level="healthy",
                    audit_readiness_score=None,
                )
            )
            result = await session.execute(stmt)
            await session.commit()
            return result.rowcount or 0
    finally:
        await engine.dispose()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Επαναφορά της βασικής γραμμής κινδύνου των επιχειρήσεων (μη καταστροφικό)."
    )
    parser.add_argument("--tenant", type=str, default=None)
    parser.add_argument("--company", type=str, default=None)
    return parser


def main() -> None:
    args = _build_parser().parse_args()
    tenant_id = uuid.UUID(args.tenant) if args.tenant else None
    company_id = uuid.UUID(args.company) if args.company else None
    if tenant_id is not None and company_id is not None:
        raise SystemExit("Δώστε ένα από --tenant ή --company, όχι και τα δύο.")
    updated = asyncio.run(reset_baseline(tenant_id=tenant_id, company_id=company_id))
    print(f"[reset-risk] Ενημερώθηκαν {updated} επιχειρήσεις: risk_score=0, "
          "risk_level=healthy, audit_readiness_score=NULL.")


if __name__ == "__main__":
    main()