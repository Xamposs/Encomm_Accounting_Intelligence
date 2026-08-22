"""Deterministic synthetic generator tests (blueprint §28).

Proves: same seed → identical bytes; row counts exact; monetary values are
Decimals; no real credentials/external APIs are used; every intentional
discrepancy category is present and independently recountable.
"""

from __future__ import annotations

import csv
import json
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

from app.synthetic import (
    DEFAULT_SEED,
    DISCREPANCIES,
    SyntheticGenerator,
    count_discrepancies,
)


@pytest.fixture()
def out_dir() -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


def test_same_seed_same_output_bytes(out_dir: Path):
    a = SyntheticGenerator(seed=42).write_all(out_dir / "a")
    b = SyntheticGenerator(seed=42).write_all(out_dir / "b")
    c = SyntheticGenerator(seed=43).write_all(out_dir / "c")
    for name in ("companies.csv", "invoices.csv", "mydata_records.csv", "transactions.csv"):
        assert (out_dir / "a" / name).read_bytes() == (out_dir / "b" / name).read_bytes()
        assert (out_dir / "a" / name).read_bytes() != (out_dir / "c" / name).read_bytes()
    assert a == b and a != c


def test_manifest_counts_default(out_dir: Path):
    manifest = SyntheticGenerator(seed=DEFAULT_SEED).write_all(out_dir)
    assert manifest["companies"] == 100
    assert manifest["invoices"] == 20_000
    assert manifest["mydata_records"] == 20_000
    assert manifest["transactions"] == 20_000
    assert sum(manifest["discrepancies"].values()) == 500


def test_monetary_values_are_decimal(out_dir: Path):
    SyntheticGenerator(seed=DEFAULT_SEED).write_all(out_dir)
    with (out_dir / "invoices.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            for column in ("net_amount", "vat_amount", "gross_amount"):
                Decimal(row[column])  # raises on non-Decimal-parseable value
    with (out_dir / "transactions.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            Decimal(row["amount"])
            Decimal(row["vat_amount"])


def test_no_real_credentials_or_api_usage(out_dir: Path):
    # The module must not reference credentials or network endpoints.
    import inspect

    from app.synthetic import generator as module

    source = inspect.getsource(module)
    for banned in ("password", "api_key", "token", "http://", "https://", "requests", "aade"):
        assert banned not in source, f"generator references banned token {banned!r}"


def test_all_discrepancy_categories_present_and_recountable(out_dir: Path):
    manifest = SyntheticGenerator(seed=DEFAULT_SEED).write_all(out_dir)
    recount = count_discrepancies(
        out_dir / "invoices.csv", out_dir / "mydata_records.csv"
    )
    assert recount == manifest["discrepancies"]
    for category in DISCREPANCIES:
        assert recount[category] > 0, f"missing category: {category}"


def test_company_tax_ids_are_unique(out_dir: Path):
    """Prevent regression: every generated company must have a distinct AFM."""
    SyntheticGenerator(seed=DEFAULT_SEED).write_all(out_dir)
    with (out_dir / "companies.csv").open(encoding="utf-8") as handle:
        tax_ids = [row["tax_id"] for row in csv.DictReader(handle)]
    assert len(tax_ids) == len(set(tax_ids)) == 100
    assert all(len(t) == 9 and t.isdigit() for t in tax_ids)


def test_scaled_small_run_still_deterministic(out_dir: Path):
    """A tiny run (used by the committed fixture set) stays consistent."""
    gen = SyntheticGenerator(seed=7)
    invoices = out_dir / "invoices_small.csv"
    mydata = out_dir / "mydata_small.csv"
    d1 = gen.write_invoices_and_mydata(invoices, mydata, invoice_count=2_000, mydata_count=2_000)
    d2 = SyntheticGenerator(seed=7).write_invoices_and_mydata(
        out_dir / "invoices_small2.csv", out_dir / "mydata_small2.csv",
        invoice_count=2_000, mydata_count=2_000,
    )
    assert d1 == d2
    assert (invoices).read_bytes() == (out_dir / "invoices_small2.csv").read_bytes()


def test_manifest_json_written(out_dir: Path):
    SyntheticGenerator(seed=99).write_all(out_dir)
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 99
    assert manifest["discrepancies"]["suspected_duplicate"] == DISCREPANCIES["suspected_duplicate"]