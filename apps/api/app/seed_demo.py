"""Demo seed command (Part G).

Creates the synthetic demo tenant + users, generates the deterministic CSV
dataset if it does not already exist, and imports it through the SAME
normalization/import services used by the HTTP API. Fully idempotent: re-running
creates no duplicates and never regenerates an existing dataset.

Usage (from the monorepo root, once Docker/PostgreSQL is up):

    cd apps/api
    uv run python -m app.seed_demo          # full demo dataset (60k rows)

CLI flags:
    --out DIR       where to write generated CSVs (default sample-data/generated)
    --companies N   override company count
    --invoices N    override invoice count
    --mydata N      override myDATA record count
    --transactions N override transaction count

After seeding, set ENCOMM_DEV_TENANT_ID = <printed UUID> in .env so the dev
tenant-context resolver (and the portfolio UI) targets the demo account.
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import build_engine
from app.models.tenant import Tenant
from app.models.user import User
from app.services.imports import (
    import_companies_csv,
    import_invoices_csv,
    import_mydata_csv,
    import_transactions_csv,
)
from app.synthetic import DEFAULT_SEED, SyntheticGenerator, count_discrepancies

DEMO_TENANT_NAME = "ΛΟΓΙΣΤΙΚΟ ΓΡΑΦΕΙΟ ΕΠΙΔΕΙΞΗΣ ENCOMM"
DEMO_TENANT_TAX_ID = "099000000"
DEMO_PASSWORD = "encomm-demo"  # synthetic, dev-only, documented

DEMO_USERS = [
    ("owner@encomm.demo", "Γιώργος ΕΝCOMM", "owner"),
    ("manager@encomm.demo", "Μαρία ΕΝCOMM", "manager"),
    ("accountant@encomm.demo", "Κώστας ΕΝCOMM", "accountant"),
    ("reviewer@encomm.demo", "Ελένη ΕΝCOMM", "reviewer"),
    ("viewer@encomm.demo", "Νίκος ΕΝCOMM", "viewer"),
]


def _root() -> Path:
    # apps/api/app/seed_demo.py -> parents[3] = monorepo root
    return Path(__file__).resolve().parents[3]


async def _ensure_tenant_and_users(session) -> Tenant:
    result = await session.scalar(
        select(Tenant).where(Tenant.tax_id == DEMO_TENANT_TAX_ID)
    )
    if result is not None:
        return result
    from app.core.security import hash_password  # argon2id

    tenant = Tenant(name=DEMO_TENANT_NAME, tax_id=DEMO_TENANT_TAX_ID)
    session.add(tenant)
    await session.flush()
    for email, full_name, role in DEMO_USERS:
        session.add(
            User(
                tenant_id=tenant.id,
                email=email,
                full_name=full_name,
                role=role,
                password_hash=hash_password(DEMO_PASSWORD),
                is_active=True,
            )
        )
    await session.commit()
    await session.refresh(tenant)
    return tenant


async def _import_file(session, tenant_id, kind: str, out_dir: Path) -> tuple[int, int]:
    loader = {
        "companies": import_companies_csv,
        "invoices": import_invoices_csv,
        "mydata": import_mydata_csv,
        "transactions": import_transactions_csv,
    }[kind]
    filename = {"companies": "companies.csv", "invoices": "invoices.csv",
                "mydata": "mydata_records.csv", "transactions": "transactions.csv"}[kind]
    data = (out_dir / filename).read_bytes()
    result = await loader(session, tenant_id=tenant_id, filename=filename, data=data)
    return result.imported_rows, result.rejected_rows


async def _seed(args: argparse.Namespace) -> int:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    except Exception as exc:  # noqa: BLE001
        print(f"[seed] Σφάλμα σύνδεσης/δημιουργίας σχήματος: {exc}")
        return 1

    from sqlalchemy.ext.asyncio import async_sessionmaker

    factory = async_sessionmaker(engine, expire_on_commit=False)
    out_dir = Path(args.out).resolve()

    async with factory() as session:
        tenant = await _ensure_tenant_and_users(session)
        print(f"[seed] Ενοικιαστής: {tenant.id} ({DEMO_TENANT_NAME})")

        # 1) generate only if not present (never overwrite an existing set)
        manifest_path = out_dir / "manifest.json"
        if not manifest_path.exists():
            print(f"[seed] Γεννάται το συνθετικό σύνολο στο {out_dir} …")
            gen = SyntheticGenerator(seed=args.seed)
            if args.scale == "small":
                manifest = SyntheticGenerator(seed=args.seed).write_small(out_dir)
            else:
                manifest = gen.write_all(out_dir)
            print(f"[seed] Δημιουργήθηκαν {manifest['companies']} επιχειρήσεις, "
                  f"{manifest['invoices']} παραστατικά, {manifest['mydata_records']} "
                  f"myDATA, {manifest['transactions']} συναλλαγές.")
        else:
            print(f"[seed] Το σύνολο υπάρχει ήδη ({manifest_path}) — παράβλεψη της παραγωγής.")

        # 2) import through the SAME services the API uses (row-level idempotent)
        print("[seed] Εισαγωγή …")
        results = {
            "companies": await _import_file(session, tenant.id, "companies", out_dir),
            "invoices": await _import_file(session, tenant.id, "invoices", out_dir),
            "mydata": await _import_file(session, tenant.id, "mydata", out_dir),
            "transactions": await _import_file(session, tenant.id, "transactions", out_dir),
        }

    # 3) Greek summary + discrepancy recount
    print("\n=== ΣΥΝΟΨΗ ΕΙΣΑΓΩΓΗΣ (ελληνικά) ===")
    for kind, (imported, rejected) in results.items():
        print(f"  {kind:12s} εισαχθέντα={imported:>6} απορριφθέντα={rejected}")
    invoice_path, mydata_path = out_dir / "invoices.csv", out_dir / "mydata_records.csv"
    if invoice_path.exists() and mydata_path.exists():
        disc = count_discrepancies(invoice_path, mydata_path)
        print("  Προγραμματισμένες αποκλίσεις ERP/myDATA:")
        for cat, n in disc.items():
            print(f"    {cat:24s} {n}")
    print("\nΣτήστε τώρα στον φάκελο .env:")
    print(f"  ENCOMM_DEV_TENANT_ID={tenant.id}")
    print("και ξεκινήστε: docker compose up -d --build  (ή make docker-up)")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ENCOMM demo seed (Ελληνικά).")
    parser.add_argument("--out", default=str(_root() / "sample-data" / "generated"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--scale", choices=["full", "small"], default="full",
                        help="small = γρήγορο fixture σετ (λιγότερες γραμμές)")
    return parser


def main() -> None:
    args = _build_parser().parse_args()
    raise SystemExit(asyncio.run(_seed(args)))


if __name__ == "__main__":
    main()