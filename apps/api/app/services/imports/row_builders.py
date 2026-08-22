"""CSV row builders — one per entity contract (blueprint §7 + §10).

Each builder validates/normalizes one raw CSV row into ORM model keyword
arguments. All lookups (company by external id) are tenant-scoped by the
`company_lookup` map built inside the import engine from the tenant's own
companies — never from cross-tenant data.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from encomm_domain.enums import CompanyStatus, RiskLevel

from app.models.company import ClientCompany
from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.models.transaction import AccountingTransaction

from .checksum import row_checksum
from .core import CsvImportSpec, RowError
from .normalize import (
    NormalizationError,
    clean_text,
    parse_date,
    parse_decimal,
    parse_enum,
    parse_tz_datetime,
    require_text,
)

# Risk is DERIVED state produced by the deterministic risk engine after
# reconciliation (Phase 3A). CSV columns for risk are deliberately ignored:
# newly imported companies always start risk_score=0 / risk_level=healthy and
# audit_readiness_score=NULL until the engines run.


def _with_payload(normalized: dict[str, Any], raw_row: dict[str, str]) -> dict[str, Any]:
    """Attach the original source record (as parsed from the CSV — plain
    strings, JSON-safe) plus the deterministic checksum of the *normalized*
    values. ENCOMM-internal UUIDs never live in the payload."""
    normalized["raw_payload"] = dict(raw_row)
    normalized["raw_payload_checksum"] = row_checksum(normalized)
    return normalized


def _error(err: NormalizationError, row_idx: int) -> list[RowError]:
    return [RowError(row=row_idx, code=err.code, message=err.message)]


def _activity_codes(value: Any, row_idx: int) -> list[str] | None:
    text_value = clean_text(value)
    if text_value is None:
        return None
    codes = [part.strip() for part in text_value.split(";") if part.strip()]
    for code in codes:
        if not code.replace(".", "").isdigit() or len(code) > 8:
            raise NormalizationError(
                "invalid_activity_code",
                f"Μη έγκυρος κωδικός δραστηριότητας «{code}».",
            )
    return codes


# --------------------------------------------------------------------------- company
def _build_company(
    tenant_id: uuid.UUID,
    company_lookup: dict[str, uuid.UUID],
    row: dict[str, str],
    row_idx: int,
) -> tuple[dict[str, Any] | None, list[RowError]]:
    try:
        values: dict[str, Any] = {
            "tenant_id": tenant_id,
            "external_id": clean_text(row.get("external_id"), max_len=100),
            "tax_id": require_text(row.get("tax_id"), "ΑΦΜ", max_len=20),
            "legal_name": require_text(row.get("legal_name"), "Επωνυμία", max_len=300),
            "trade_name": clean_text(row.get("trade_name"), max_len=300),
            "legal_form": clean_text(row.get("legal_form"), max_len=100),
            "activity_codes": _activity_codes(row.get("activity_codes"), row_idx),
            "vat_regime": clean_text(row.get("vat_regime"), max_len=50),
            "tax_office": clean_text(row.get("tax_office"), max_len=200),
            "status": parse_enum(
                row.get("status"),
                "Κατάσταση",
                {status.value for status in CompanyStatus},
                CompanyStatus.ACTIVE.value,
            ),
            # Derived risk fields always start at their neutral baseline; the
            # deterministic risk engine owns them from the first reconciliation.
            "risk_level": RiskLevel.HEALTHY.value,
            "risk_score": 0,
        }
    except NormalizationError as err:
        return None, _error(err, row_idx)
    return values, []


COMPANY_SPEC = CsvImportSpec(
    entity_type="company",
    source="companies",
    model=ClientCompany,
    required_columns=frozenset(
        ["external_id", "tax_id", "legal_name", "trade_name", "legal_form",
         "activity_codes", "vat_regime", "tax_office", "status"]
    ),
    key_column="tax_id",
    build_row=_build_company,
)


# ---------------------------------------------------------------------------- invoice
def _build_invoice(
    tenant_id: uuid.UUID,
    company_lookup: dict[str, uuid.UUID],
    row: dict[str, str],
    row_idx: int,
) -> tuple[dict[str, Any] | None, list[RowError]]:
    company_ext = clean_text(row.get("company_external_id"))
    company_id = company_lookup.get(company_ext) if company_ext else None
    if company_id is None:
        return None, [
            RowError(
                row=row_idx,
                code="unknown_company",
                message=(
                    f"Δεν βρέθηκε η επιχείρηση με κωδικό «{company_ext or ''}» "
                    "για τον ενεργό ενοικιαστή."
                ),
            )
        ]
    try:
        normalized: dict[str, Any] = {
            "tenant_id": tenant_id,
            "company_id": company_id,
            "source": "erp",
            "source_external_id": require_text(
                row.get("external_id"), "Κωδικός παραστατικού", max_len=100
            ),
            "mark": clean_text(row.get("mark"), max_len=64),
            "uid": clean_text(row.get("uid"), max_len=64),
            "issuer_tax_id": require_text(row.get("issuer_tax_id"), "ΑΦΜ Εκδότη", max_len=20),
            "receiver_tax_id": require_text(
                row.get("receiver_tax_id"), "ΑΦΜ Λήπτη", max_len=20
            ),
            "invoice_type": require_text(row.get("invoice_type"), "Τύπος", max_len=100),
            "issue_date": parse_date(row.get("issue_date"), "Ημερομηνία Έκδοσης"),
            "net_amount": parse_decimal(row.get("net_amount"), "Καθαρή Αξία"),
            "vat_amount": parse_decimal(row.get("vat_amount"), "ΦΠΑ"),
            "gross_amount": parse_decimal(row.get("gross_amount"), "Μικτή Αξία"),
            "currency": clean_text(row.get("currency"), max_len=3) or "EUR",
            "classification_code": clean_text(row.get("classification_code"), max_len=10),
            "status": clean_text(row.get("status"), max_len=20) or "issued",
        }
    except NormalizationError as err:
        return None, _error(err, row_idx)
    # raw_payload = the original source row (JSON-safe strings only).
    return _with_payload(normalized, row), []


INVOICE_SPEC = CsvImportSpec(
    entity_type="invoice",
    source="erp",
    model=Invoice,
    required_columns=frozenset(
        ["external_id", "company_external_id", "mark", "uid", "issuer_tax_id",
         "receiver_tax_id", "invoice_type", "issue_date", "net_amount",
         "vat_amount", "gross_amount", "currency", "classification_code", "status"]
    ),
    key_column="source_external_id",
    build_row=_build_invoice,
)


# ------------------------------------------------------------------------ myDATA
def _build_mydata(
    tenant_id: uuid.UUID,
    company_lookup: dict[str, uuid.UUID],
    row: dict[str, str],
    row_idx: int,
) -> tuple[dict[str, Any] | None, list[RowError]]:
    company_ext = clean_text(row.get("company_external_id"))
    company_id = company_lookup.get(company_ext) if company_ext else None
    if company_id is None:
        return None, [
            RowError(
                row=row_idx,
                code="unknown_company",
                message=(
                    f"Δεν βρέθηκε η επιχείρηση με κωδικό «{company_ext or ''}» "
                    "για τον ενεργό ενοικιαστή."
                ),
            )
        ]
    try:
        normalized: dict[str, Any] = {
            "tenant_id": tenant_id,
            "company_id": company_id,
            "source": "mydata",
            "source_external_id": clean_text(row.get("mark"), max_len=64),
            "mark": require_text(row.get("mark"), "Mark myDATA", max_len=64),
            "uid": clean_text(row.get("uid"), max_len=64),
            "record_type": require_text(row.get("record_type"), "Τύπος εγγραφής", max_len=100),
            "issue_date": parse_date(row.get("issue_date"), "Ημερομηνία Έκδοσης"),
            "issuer_tax_id": require_text(row.get("issuer_tax_id"), "ΑΦΜ Εκδότη", max_len=20),
            "receiver_tax_id": require_text(row.get("receiver_tax_id"), "ΑΦΜ Λήπτη", max_len=20),
            "net_amount": parse_decimal(row.get("net_amount"), "Καθαρή Αξία"),
            "vat_amount": parse_decimal(row.get("vat_amount"), "ΦΠΑ"),
            "gross_amount": parse_decimal(row.get("gross_amount"), "Μικτή Αξία"),
            "classification": clean_text(row.get("classification"), max_len=10),
        }
    except NormalizationError as err:
        return None, _error(err, row_idx)
    # raw_payload = the original source row (JSON-safe only).
    return _with_payload(normalized, row), []


MYDATA_SPEC = CsvImportSpec(
    entity_type="mydata_record",
    source="mydata",
    model=MyDataRecord,
    required_columns=frozenset(
        ["mark", "uid", "company_external_id", "record_type", "issue_date",
         "issuer_tax_id", "receiver_tax_id", "net_amount", "vat_amount",
         "gross_amount", "classification"]
    ),
    key_column="mark",
    build_row=_build_mydata,
)


# -------------------------------------------------------------------- transaction
def _build_transaction(
    tenant_id: uuid.UUID,
    company_lookup: dict[str, uuid.UUID],
    row: dict[str, str],
    row_idx: int,
) -> tuple[dict[str, Any] | None, list[RowError]]:
    company_ext = clean_text(row.get("company_external_id"))
    company_id = company_lookup.get(company_ext) if company_ext else None
    if company_id is None:
        return None, [
            RowError(
                row=row_idx,
                code="unknown_company",
                message=(
                    f"Δεν βρέθηκε η επιχείρηση με κωδικό «{company_ext or ''}» "
                    "για τον ενεργό ενοικιαστή."
                ),
            )
        ]
    try:
        normalized: dict[str, Any] = {
            "tenant_id": tenant_id,
            "company_id": company_id,
            "source": "erp",
            "source_external_id": require_text(
                row.get("external_id"), "Κωδικός συναλλαγής", max_len=100
            ),
            "transaction_type": require_text(
                row.get("transaction_type"), "Τύπος συναλλαγής", max_len=100
            ),
            "transaction_date": parse_tz_datetime(row.get("date"), "Ημερομηνία"),
            "amount": parse_decimal(row.get("amount"), "Ποσό"),
            "vat_amount": parse_decimal(
                row.get("vat_amount"), "ΦΠΑ", required=False, min_value=Decimal("0")
            )
            or Decimal("0"),
            "counterparty_tax_id": clean_text(row.get("counterparty_tax_id"), max_len=20),
            "category": clean_text(row.get("category"), max_len=100),
            "reference": clean_text(row.get("reference"), max_len=200),
        }
    except NormalizationError as err:
        return None, _error(err, row_idx)
    # raw_payload = the original source row (JSON-safe only).
    return _with_payload(normalized, row), []


TRANSACTION_SPEC = CsvImportSpec(
    entity_type="transaction",
    source="erp",
    model=AccountingTransaction,
    required_columns=frozenset(
        ["external_id", "company_external_id", "transaction_type", "date",
         "amount", "vat_amount", "counterparty_tax_id", "category", "reference"]
    ),
    key_column="source_external_id",
    build_row=_build_transaction,
)