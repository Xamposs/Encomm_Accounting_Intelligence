"""Deterministic synthetic data generator (blueprint §28).

Produces Greek-style, fully synthetic demonstration CSVs for the four import
contracts:

    companies.csv       100 ελληνικές επιχειρήσεις
    invoices.csv        20.000 ERP παραστατικά
    mydata_records.csv  20.000 εγγραφές myDATA
    transactions.csv    20.000 λογιστικές συναλλαγές

Determinism: the same `seed` always produces byte-identical CSVs — every
random draw goes through one `random.Random(seed)` instance. No real personal
data, no real tax IDs (synthetic 099…… series), no credentials, no external
APIs. All amounts are EUR with two decimals.

Intentional ERP/myDATA discrepancy categories (target ≈ 500, blueprint §11
statuses) are baked in so future reconciliation work has a known truth:
  missing_in_mydata          — ERP invoice with no myDATA record (100)
  missing_in_erp             — myDATA record with no ERP invoice (100)
  amount_difference          — same mark, different net/gross amount (90)
  vat_difference             — same net amount, different VAT (90)
  classification_difference  — same amounts, different classification (70)
  suspected_duplicate        — same mark issued twice in the ERP (50)
"""

from __future__ import annotations

import csv
import json
import random
import uuid
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

DEFAULT_SEED = 20260822

# ----------------------------------------------------------------------- pools
TRADE_ROOTS = (
    "ΑΛΦΑ", "ΒΗΤΑ", "ΓΑΜΜΑ", "ΔΕΛΤΑ", "ΕΨΙΛΟΝ", "ΖΗΤΑ", "ΗΤΑ", "ΘΗΤΑ",
    "ΙΩΤΑ", "ΚΑΠΠΑ", "ΛΑΜΔΑ", "ΜΙ", "ΝΙ", "ΞΙ", "ΟΜΙΚΡΟΝ", "ΠΙ", "ΡΟ",
    "ΣΙΓΜΑ", "ΤΑΥ", "ΥΨΙΛΟΝ", "ΦΙ", "ΧΙ", "ΨΙ", "ΩΜΕΓΑ",
)
LEGAL_FORMS = (
    "ΑΝΩΝΥΜΗ ΕΤΑΙΡΕΙΑ",
    "ΙΔΙΩΤΙΚΗ ΚΕΦΑΛΑΙΟΥΧΙΚΗ ΕΤΑΙΡΕΙΑ",
    "ΟΜΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ",
    "ΕΤΕΡΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ",
    "ΑΤΟΜΙΚΗ ΕΠΙΧΕΙΡΗΣΗ",
    "ΣΥΝΕΤΑΙΡΙΣΜΟΣ",
    "ΜΟΝΟΠΡΟΣΩΠΗ Α.Ε.",
)
LEGAL_SUFFIX = {
    "ΑΝΩΝΥΜΗ ΕΤΑΙΡΕΙΑ": "Α.Ε.",
    "ΙΔΙΩΤΙΚΗ ΚΕΦΑΛΑΙΟΥΧΙΚΗ ΕΤΑΙΡΕΙΑ": "Ι.Κ.Ε.",
    "ΟΜΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ": "Ο.Ε.",
    "ΕΤΕΡΟΡΡΥΘΜΗ ΕΤΑΙΡΕΙΑ": "Ε.Ε.",
    "ΑΤΟΜΙΚΗ ΕΠΙΧΕΙΡΗΣΗ": "",
    "ΣΥΝΕΤΑΙΡΙΣΜΟΣ": "",
    "ΜΟΝΟΠΡΟΣΩΠΗ Α.Ε.": "Α.Ε.",
}
VAT_REGIMES = ("Κανονικό καθεστώς", "Κανονικό καθεστώς", "Ειδικό καθεστώς αγροτών")
TAX_OFFICES = (
    "ΑΘΗΝΩΝ", "ΠΕΙΡΑΙΩΣ", "ΘΕΣΣΑΛΟΝΙΚΗΣ", "ΠΑΤΡΩΝ", "ΗΡΑΚΛΕΙΟΥ",
    "ΛΑΡΙΣΑΣ", "ΒΟΛΟΥ", "ΙΩΑΝΝΙΝΩΝ", "ΧΑΝΙΩΝ", "ΡΟΔΟΥ",
)
ACTIVITY_CODES = (
    "10.11", "10.12", "46.46", "47.11", "47.19", "41.20", "42.99",
    "56.10", "62.01", "69.20", "70.22", "71.12", "86.10", "01.11", "01.13",
)
INVOICE_TYPES = ("Τιμολόγιο πώλησης", "Τιμολόγιο παροχής υπηρεσιών", "Πιστωτικό τιμολόγιο")
TRANSACTION_TYPES = ("Πώληση", "Αγορά", "Επιστροφή")
CATEGORIES = ("Έσοδα", "Πρώτες ύλες", "Αμοιβές", "Ενοίκια", "Επενδύσεις")
CLASSIFICATION_CODES = ("301", "302", "101", "102")

COMPANY_HEADERS = (
    "external_id,tax_id,legal_name,trade_name,legal_form,activity_codes,"
    "vat_regime,tax_office,status,risk_level"
).split(",")
INVOICE_HEADERS = (
    "external_id,company_external_id,mark,uid,issuer_tax_id,receiver_tax_id,"
    "invoice_type,issue_date,net_amount,vat_amount,gross_amount,currency,"
    "classification_code,status"
).split(",")
MYDATA_HEADERS = (
    "mark,uid,company_external_id,record_type,issue_date,issuer_tax_id,"
    "receiver_tax_id,net_amount,vat_amount,gross_amount,classification"
).split(",")
TRANSACTION_HEADERS = (
    "external_id,company_external_id,transaction_type,date,amount,vat_amount,"
    "counterparty_tax_id,category,reference"
).split(",")

# Default discrepancy composition (sums to 500 while keeping the ERP/myDATA
# row counts exactly equal to the requested totals; missing_in_erp is derived
# from the file math and overwritten with the actual value at generation).
DISCREPANCIES = {
    "missing_in_mydata": 75,
    "missing_in_erp": 125,
    "amount_difference": 90,
    "vat_difference": 90,
    "classification_difference": 70,
    "suspected_duplicate": 50,
}

_START_DATE = date(2026, 1, 1)
_END_DATE = date(2026, 6, 30)
_COMPANY_COUNT = 100


class SyntheticGenerator:
    """Deterministic generator; identical seed → identical files.

    `company_count` is the ACTIVE company pool: `write_companies` writes that
    many companies and every invoice/myDATA/transaction row references only
    those companies (`company_external_id` ALWAYS resolves to an existing
    generated company — the small fixture set therefore imports with zero
    rejected rows). Defaults to the full 100-company pool.
    """

    def __init__(self, seed: int = DEFAULT_SEED, company_count: int = _COMPANY_COUNT):
        self.seed = seed
        self.company_count = company_count
        self.rng = random.Random(seed)
        self._tax_ids = [self._tax_id(i) for i in range(1, _COMPANY_COUNT + 1)]

    # ------------------------------------------------------------- primitives
    def _tax_id(self, index: int) -> str:
        """Synthetic 9-digit Greek AFM, unique per index (099000001…)."""
        return f"0{99000000 + index:08d}"

    def _mark(self, index: int) -> str:
        """16-digit myDATA-style registry number, synthetic."""
        return f"2{900000000000000 + index}"

    def _uid(self, index: int) -> str:
        """Deterministic UUID-style UID (v5 over a synthetic namespace)."""
        return str(uuid.uuid5(uuid.NAMESPACE_OID, f"encomm-synthetic-{index}"))

    def _pair_tax_ids(self, own_index: int) -> tuple[str, str]:
        """Issuer/receiver pair; one side is the company's own synthetic AFM."""
        own = self._tax_id(own_index)
        other = f"099{self.rng.randint(0, 999999):06d}"
        if self.rng.random() < 0.7:
            return own, other
        return other, own

    def _money(self, low: int, high: int) -> Decimal:
        return Decimal(f"{self.rng.randint(low, high)}.{self.rng.randint(0, 99):02d}")

    def _date(self) -> date:
        span = (_END_DATE - _START_DATE).days
        return _START_DATE + timedelta(days=self.rng.randint(0, span))

    def _vat(self, net: Decimal) -> Decimal:
        rate = self.rng.choice((Decimal("0.24"), Decimal("0.24"), Decimal("0.13"), Decimal("0.06")))
        return (net * rate).quantize(Decimal("0.01"))

    def _company_external(self, index: int) -> str:
        return f"ERP-{((index - 1) % self.company_count) + 1:04d}"

    # ---------------------------------------------------------------- companies
    def write_companies(self, path: Path, count: int | None = None) -> None:
        """Write `count` companies (default: the active pool size) and make
        that count the active pool for the invoice/myDATA/transaction files,
        so every company_external_id below references an existing company."""
        count = count if count is not None else self.company_count
        statuses = ("active", "active", "active", "inactive")
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COMPANY_HEADERS)
            for i in range(1, count + 1):
                trade = self.rng.choice(TRADE_ROOTS)
                form = self.rng.choice(LEGAL_FORMS)
                legal_name = f"{trade} {LEGAL_SUFFIX[form]}".strip()
                # Risk is DERIVED state produced by the deterministic risk
                # engine (app.services.reconciliation.risk) — never a synthetic
                # placeholder. Newly generated companies start healthy/0.
                risk_level = "healthy"
                writer.writerow(
                    [
                        f"ERP-{i:04d}",
                        self._tax_id(i),
                        legal_name,
                        trade,
                        form,
                        ";".join(self.rng.sample(ACTIVITY_CODES, k=2)),
                        self.rng.choice(VAT_REGIMES),
                        self.rng.choice(TAX_OFFICES),
                        statuses[i % len(statuses)],
                        risk_level,
                    ]
                )
        self.company_count = count  # active pool = what was actually written

    # ---------------------------------------------------- invoices + myDATA
    def write_invoices_and_mydata(
        self,
        invoice_path: Path,
        mydata_path: Path,
        *,
        invoice_count: int = 20_000,
        mydata_count: int = 20_000,
    ) -> dict[str, int]:
        """Stream both files with the intentional discrepancy matrix.

        Returns the exact per-category discrepancy counts produced; same seed
        always returns the same counts.
        """
        discrep = dict(DISCREPANCIES)
        shared = (
            discrep["amount_difference"]
            + discrep["vat_difference"]
            + discrep["classification_difference"]
            + discrep["suspected_duplicate"]
        )
        matched = invoice_count - shared - discrep["missing_in_mydata"]
        # Categories that DO write a myDATA row (duplicates share the base
        # mark's record — they add ERP rows only).
        mydata_shared = (
            discrep["amount_difference"]
            + discrep["vat_difference"]
            + discrep["classification_difference"]
        )
        missing_in_erp = mydata_count - (matched + mydata_shared)
        discrep["missing_in_erp"] = missing_in_erp  # actual derived count

        base_marks: list[int] = []  # matched-base mark indices (for duplicates)

        with invoice_path.open("w", encoding="utf-8", newline="") as inv_h, mydata_path.open(
            "w", encoding="utf-8", newline=""
        ) as my_h:
            inv_w = csv.writer(inv_h)
            my_w = csv.writer(my_h)
            inv_w.writerow(INVOICE_HEADERS)
            my_w.writerow(MYDATA_HEADERS)

            row = 0

            def next_external() -> str:
                nonlocal row
                row += 1
                return f"INV-{row:05d}"

            def mydata_line(
                mark: str, uid: str, company: str, issuer: str, receiver: str,
                net: Decimal, vat: Decimal, classification: str,
            ) -> None:
                my_w.writerow(
                    [mark, uid, company, "Αρχική έκδοση", self._date(), issuer,
                     receiver, net, vat, net + vat, classification]
                )

            def invoice_line(
                company: str, external: str, mark: str, uid: str, issuer: str,
                receiver: str, net: Decimal, vat: Decimal, classification: str,
                status: str,
            ) -> None:
                inv_w.writerow(
                    [external, company, mark, uid, issuer, receiver,
                     self.rng.choice(INVOICE_TYPES), self._date(), net, vat,
                     net + vat, "EUR", classification, status]
                )

            # ---- 1. matched base: identical ERP + myDATA ----
            for i in range(1, matched + 1):
                company = self._company_external(i)
                issuer, receiver = self._pair_tax_ids(i)
                net = self._money(100, 20_000)
                vat = self._vat(net)
                classification = self.rng.choice(CLASSIFICATION_CODES)
                status = "issued" if self.rng.random() < 0.6 else "paid"
                mark, uid = self._mark(i), self._uid(i)
                invoice_line(company, next_external(), mark, uid, issuer, receiver,
                             net, vat, classification, status)
                mydata_line(mark, uid, company, issuer, receiver, net, vat, classification)
                base_marks.append(i)

            mark_delta = matched + 1

            # ---- 2. ERP-only: missing_in_mydata (empty mark) ----
            for _ in range(discrep["missing_in_mydata"]):
                company = self._company_external(self.rng.randint(1, self.company_count))
                issuer, receiver = self._pair_tax_ids(
                    self.rng.randint(1, self.company_count)
                )
                net = self._money(100, 20_000)
                vat = self._vat(net)
                invoice_line(company, next_external(), "", "", issuer, receiver,
                             net, vat, self.rng.choice(CLASSIFICATION_CODES), "issued")

            # ---- 3a. amount_difference: same mark, ERP net ≠ myDATA net ----
            for _ in range(discrep["amount_difference"]):
                company = self._company_external(mark_delta)
                issuer, receiver = self._pair_tax_ids(mark_delta)
                net_my = self._money(100, 20_000)
                vat_my = self._vat(net_my)
                net_erp = net_my + Decimal("0.01")  # 1-cent drift
                mark, uid = self._mark(mark_delta), self._uid(mark_delta)
                invoice_line(company, next_external(), mark, uid, issuer, receiver,
                             net_erp, vat_my, "301", "issued")
                mydata_line(mark, uid, company, issuer, receiver, net_my, vat_my, "301")
                mark_delta += 1

            # ---- 3b. vat difference (same net, different VAT) ----
            for _ in range(discrep["vat_difference"]):
                company = self._company_external(mark_delta)
                issuer, receiver = self._pair_tax_ids(mark_delta)
                net = self._money(100, 20_000)
                # Rate deliberately ≠ 0.24 so the ERP/myDATA VAT always differs.
                vat_erp = (net * self.rng.choice((Decimal("0.13"), Decimal("0.06")))).quantize(
                    Decimal("0.01")
                )
                vat_my = (net * Decimal("0.24")).quantize(Decimal("0.01"))
                mark, uid = self._mark(mark_delta), self._uid(mark_delta)
                invoice_line(company, next_external(), mark, uid, issuer, receiver,
                             net, vat_erp, "302", "issued")
                mydata_line(mark, uid, company, issuer, receiver, net, vat_my, "302")
                mark_delta += 1

            # ---- 3c. classification difference (same amounts) ----
            for _ in range(discrep["classification_difference"]):
                company = self._company_external(mark_delta)
                issuer, receiver = self._pair_tax_ids(mark_delta)
                net = self._money(100, 20_000)
                vat = self._vat(net)
                mark, uid = self._mark(mark_delta), self._uid(mark_delta)
                invoice_line(company, next_external(), mark, uid, issuer, receiver,
                             net, vat, "102", "issued")
                mydata_line(mark, uid, company, issuer, receiver, net, vat, "301")
                mark_delta += 1

            # ---- 4. suspected duplicates: re-issue a base mark ----
            dup_sources = [
                self.rng.choice(base_marks)
                for _ in range(discrep["suspected_duplicate"])
            ]
            for source in dup_sources:
                company = self._company_external(mark_delta)
                issuer, receiver = self._pair_tax_ids(mark_delta)
                net = self._money(100, 20_000)
                vat = self._vat(net)
                invoice_line(company, next_external(), self._mark(source), self._uid(source),
                             issuer, receiver, net, vat, "301", "issued")
                mark_delta += 1

            # ---- 5. myDATA-only: missing_in_erp ----
            for _ in range(missing_in_erp):
                company = self._company_external(mark_delta)
                issuer, receiver = self._pair_tax_ids(mark_delta)
                net = self._money(100, 20_000)
                vat = self._vat(net)
                mydata_line(self._mark(mark_delta), self._uid(mark_delta), company,
                            issuer, receiver, net, vat, self.rng.choice(CLASSIFICATION_CODES))
                mark_delta += 1

        return discrep

    # ---------------------------------------------------------------- transactions
    def write_transactions(self, path: Path, count: int = 20_000) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(TRANSACTION_HEADERS)
            for i in range(1, count + 1):
                amount = self._money(50, 15_000)
                when = self._date().strftime("%Y-%m-%d %H:%M:%S")
                writer.writerow(
                    [
                        f"TRX-{i:05d}",
                        self._company_external(self.rng.randint(1, self.company_count)),
                        self.rng.choice(TRANSACTION_TYPES),
                        when,
                        amount,
                        self._vat(amount),
                        f"099{self.rng.randint(0, 999999):06d}",
                        self.rng.choice(CATEGORIES),
                        f"INV-{self.rng.randint(1, 20000):05d}",
                    ]
                )

    # ------------------------------------------------------------------ facade
    def write_all(self, output_dir: Path) -> dict[str, int]:
        """Generate the four CSV files plus a manifest.json summary."""
        output_dir.mkdir(parents=True, exist_ok=True)
        companies = output_dir / "companies.csv"
        invoices = output_dir / "invoices.csv"
        mydata = output_dir / "mydata_records.csv"
        transactions = output_dir / "transactions.csv"
        self.write_companies(companies)
        discrepancies = self.write_invoices_and_mydata(invoices, mydata)
        self.write_transactions(transactions)
        manifest = {
            "seed": self.seed,
            "companies": _data_rows(companies),
            "invoices": _data_rows(invoices),
            "mydata_records": _data_rows(mydata),
            "transactions": _data_rows(transactions),
            "discrepancies": discrepancies,
        }
        (output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return manifest

    def write_small(self, output_dir: Path) -> dict[str, int]:
        """Quick fixture set for fast end-to-end checks (fewer rows, still
        keeps every intentional discrepancy category and exact totals)."""
        output_dir.mkdir(parents=True, exist_ok=True)
        companies = output_dir / "companies.csv"
        invoices = output_dir / "invoices.csv"
        mydata = output_dir / "mydata_records.csv"
        transactions = output_dir / "transactions.csv"
        self.write_companies(companies, count=20)
        discrepancies = self.write_invoices_and_mydata(
            invoices, mydata, invoice_count=1_000, mydata_count=1_000
        )
        self.write_transactions(transactions, count=500)
        manifest = {
            "seed": self.seed,
            "companies": _data_rows(companies),
            "invoices": _data_rows(invoices),
            "mydata_records": _data_rows(mydata),
            "transactions": _data_rows(transactions),
            "discrepancies": discrepancies,
        }
        (output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return manifest


def _data_rows(path: Path) -> int:
    """Count data rows (header excluded)."""
    with path.open(encoding="utf-8") as handle:
        return sum(1 for _ in handle) - 1


def count_discrepancies(invoice_path: Path, mydata_path: Path) -> dict[str, int]:
    """Independently recount the intentional ERP/myDATA discrepancy categories
    from the generated CSV files (used by tests and the seed summary)."""
    counts = {key: 0 for key in DISCREPANCIES}
    erp_marks: Counter[str] = Counter()
    erp_by_mark: dict[str, dict[str, str]] = {}
    with invoice_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            mark = (row.get("mark") or "").strip()
            if not mark:
                counts["missing_in_mydata"] += 1
                continue
            erp_marks[mark] += 1
            erp_by_mark.setdefault(mark, row)

    mydata_by_mark: dict[str, dict[str, str]] = {}
    with mydata_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            mydata_by_mark[(row.get("mark") or "").strip()] = row

    counts["suspected_duplicate"] = sum(
        n - 1 for n in erp_marks.values() if n > 1
    )
    for mark, erp in erp_by_mark.items():
        my = mydata_by_mark.get(mark)
        if my is None:
            continue
        net_e, net_m = Decimal(erp["net_amount"]), Decimal(my["net_amount"])
        vat_e, vat_m = Decimal(erp["vat_amount"]), Decimal(my["vat_amount"])
        cls_e, cls_m = erp.get("classification_code"), my.get("classification")
        if cls_e != cls_m and net_e == net_m and vat_e == vat_m:
            counts["classification_difference"] += 1
        elif vat_e != vat_m and net_e == net_m:
            counts["vat_difference"] += 1
        elif net_e != net_m:
            counts["amount_difference"] += 1

    counts["missing_in_erp"] = sum(
        1 for mark in mydata_by_mark if mark not in erp_marks
    )
    return counts