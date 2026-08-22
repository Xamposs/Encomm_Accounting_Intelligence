"""Generation-only CLI for the synthetic dataset.

Usage:
    uv run python -m app.synthetic [--out DIR] [--seed N] [--scale full|small]

Writes companies.csv / invoices.csv / mydata_records.csv / transactions.csv
plus manifest.json into `--out` (default: <repo>/sample-data/generated).
Importing the files is done separately (api: import endpoints, or app.seed_demo).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.synthetic.generator import DEFAULT_SEED, SyntheticGenerator


def main() -> None:
    parser = argparse.ArgumentParser(description="ENCOMM synthetic data generator")
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parents[3] / "sample-data" / "generated"),
        help="output directory for the generated CSVs",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--scale",
        choices=["full", "small"],
        default="full",
        help="small = quick fixture set (20 companies, 1k/1k invoices/mydata, 500 tx)",
    )
    args = parser.parse_args()

    out = Path(args.out).resolve()
    generator = SyntheticGenerator(seed=args.seed)
    manifest = (
        generator.write_small(out) if args.scale == "small" else generator.write_all(out)
    )
    print(
        json.dumps(
            {
                "output": str(out),
                "companies": manifest["companies"],
                "invoices": manifest["invoices"],
                "mydata_records": manifest["mydata_records"],
                "transactions": manifest["transactions"],
                "discrepancies": manifest["discrepancies"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    sys.exit(main())