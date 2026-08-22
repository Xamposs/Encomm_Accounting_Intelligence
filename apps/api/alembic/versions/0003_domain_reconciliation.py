"""Phase 3A domain: rules, reconciliation runs/results, findings, risk_events.

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-22 12:00:00 (+00:00)

Also seeds the initial versioned rule pack (RECON-001/002/003, VAT-002,
CLASS-001, DUP-001 — all version 1, deterministic Python implementations live
in app.rules.registry; the database stores configuration only).
"""

from __future__ import annotations

import json
import sqlalchemy as sa
from alembic import op
from datetime import date
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# The initial deterministic rule pack (blueprint §12). Config holds only
# JSON-safe parameters; all logic is implemented in Python (app.rules.registry)
# — arbitrary DB-stored expressions are never executed.
INITIAL_RULES = [
    {
        "code": "RECON-001",
        "name": "ERP invoice missing from myDATA",
        "description": (
            "Παραστατικό υπάρχει στο ERP αλλά δεν βρέθηκε αντίστοιχη εγγραφή "
            "myDATA (χωρίς MARK/UID ή χωρίς ταίριασμα)."
        ),
        "category": "reconciliation",
        "severity": "high",
        "config": {},
    },
    {
        "code": "RECON-002",
        "name": "myDATA record missing from ERP",
        "description": (
            "Εγγραφή myDATA υπάρχει στην ΑΑΔΕ αλλά δεν βρέθηκε αντίστοιχο "
            "παραστατικό στο ERP."
        ),
        "category": "reconciliation",
        "severity": "high",
        "config": {},
    },
    {
        "code": "RECON-003",
        "name": "Monetary amount mismatch",
        "description": (
            "Το παραστατικό ERP και η εγγραφή myDATA ταιριάζουν, αλλά "
            "η καθαρή αξία διαφέρει πέραν της διαμορφώσιμης ανοχής."
        ),
        "category": "reconciliation",
        "severity": "high",
        "config": {"amount_tolerance": "0.00"},
    },
    {
        "code": "VAT-002",
        "name": "VAT mismatch",
        "description": (
            "Το παραστατικό ERP και η εγγραφή myDATA έχουν ίδια καθαρή αξία, "
            "αλλά διαφορετικό ΦΠΑ πέραν της διαμορφώσιμης ανοχής."
        ),
        "category": "vat",
        "severity": "high",
        "config": {"vat_tolerance": "0.00"},
    },
    {
        "code": "CLASS-001",
        "name": "Classification mismatch",
        "description": (
            "Το παραστατικό ERP και η εγγραφή myDATA έχουν ίδια ποσά αλλά "
            "διαφορετικό κωδικό ταξινόμησης."
        ),
        "category": "classification",
        "severity": "medium",
        "config": {},
    },
    {
        "code": "DUP-001",
        "name": "Suspected duplicate ERP invoice",
        "description": (
            "Το ίδιο MARK/UID εμφανίζεται σε περισσότερα από ένα παραστατικά "
            "του ERP εντός του ενοικιαστή."
        ),
        "category": "duplicate",
        "severity": "high",
        "config": {},
    },
]


def upgrade() -> None:
    # ------------------------------------------------------------------ rules
    op.create_table(
        "rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column(
            "severity",
            sa.Enum(
                "critical",
                "high",
                "medium",
                "low",
                name="finding_severity",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("config", JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rules"),
        sa.UniqueConstraint("code", "version", name="uq_rules_code_version"),
        # NOTE: short names — the alembic naming convention (ck_%(table_name)s_
        # %(constraint_name)s) re-prefixes whatever is passed here, so the long
        # form would render ck_rules_ck_rules_… and diverge from the models.
        sa.CheckConstraint("version >= 1", name="rule_version_positive"),
        sa.CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from",
            name="rule_effective_range",
        ),
    )
    op.create_index("ix_rules_code", "rules", ["code"])

    # ------------------------------------------------------ reconciliation_runs
    op.create_table(
        "reconciliation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "running",
                "completed",
                "failed",
                name="reconciliation_run_status",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            server_default=sa.text("'running'"),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_pack_version", sa.String(length=50), nullable=False),
        sa.Column(
            "total_erp_records", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "total_mydata_records", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("counters", JSONB(), nullable=True),
        sa.Column("error_summary", JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliation_runs"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"],
            name="fk_reconciliation_runs_tenant_id_tenants", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_reconciliation_runs_company_id_client_companies", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_reconciliation_runs_tenant_id", "reconciliation_runs", ["tenant_id"])
    op.create_index(
        "ix_reconciliation_runs_company_id", "reconciliation_runs", ["company_id"]
    )

    # --------------------------------------------------- reconciliation_results
    op.create_table(
        "reconciliation_results",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("invoice_id", sa.Uuid(), nullable=True),
        sa.Column("mydata_record_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "matched",
                "missing_in_mydata",
                "missing_in_erp",
                "amount_mismatch",
                "vat_mismatch",
                "classification_mismatch",
                "duplicate_suspected",
                "manual_review",
                name="reconciliation_status",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("match_method", sa.String(length=30), nullable=True),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("amount_difference", sa.Numeric(18, 2), nullable=True),
        sa.Column("vat_difference", sa.Numeric(18, 2), nullable=True),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliation_results"),
        sa.UniqueConstraint(
            "run_id", "invoice_id", name="uq_reconciliation_results_run_invoice"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"],
            name="fk_reconciliation_results_tenant_id_tenants", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_reconciliation_results_company_id_client_companies",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["reconciliation_runs.id"],
            name="fk_reconciliation_results_run_id_reconciliation_runs", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"],
            name="fk_reconciliation_results_invoice_id_invoices", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["mydata_record_id"], ["mydata_records.id"],
            name="fk_reconciliation_results_mydata_record_id_mydata_records",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_reconciliation_results_tenant_id", "reconciliation_results", ["tenant_id"])
    op.create_index(
        "ix_reconciliation_results_company_id", "reconciliation_results", ["company_id"]
    )
    op.create_index("ix_reconciliation_results_run_id", "reconciliation_results", ["run_id"])
    op.create_index(
        "ix_reconciliation_results_invoice_id", "reconciliation_results", ["invoice_id"]
    )
    op.create_index(
        "ix_reconciliation_results_mydata_record_id",
        "reconciliation_results",
        ["mydata_record_id"],
    )
    op.create_index(
        "ix_reconciliation_results_status", "reconciliation_results", ["status"]
    )

    # --------------------------------------------------------------- findings
    op.create_table(
        "findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("rule_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column(
            "severity",
            sa.Enum(
                "critical",
                "high",
                "medium",
                "low",
                name="finding_severity",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "open",
                "reviewed",
                "resolved",
                name="finding_status",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            server_default=sa.text("'open'"),
        ),
        sa.Column("assigned_to", sa.String(length=100), nullable=True),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_findings"),
        sa.UniqueConstraint(
            "tenant_id", "fingerprint", name="uq_findings_tenant_fingerprint"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"],
            name="fk_findings_tenant_id_tenants", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_findings_company_id_client_companies", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"], ["rules.id"],
            name="fk_findings_rule_id_rules", ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_findings_tenant_id", "findings", ["tenant_id"])
    op.create_index("ix_findings_company_id", "findings", ["company_id"])
    op.create_index("ix_findings_rule_id", "findings", ["rule_id"])

    # ------------------------------------------------------------ risk_events
    op.create_table(
        "risk_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("previous_score", sa.Integer(), nullable=True),
        sa.Column("new_score", sa.Integer(), nullable=False),
        sa.Column("payload", JSONB(), nullable=True),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_risk_events"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"],
            name="fk_risk_events_tenant_id_tenants", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_risk_events_company_id_client_companies", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_risk_events_tenant_id", "risk_events", ["tenant_id"])
    op.create_index("ix_risk_events_company_id", "risk_events", ["company_id"])

    # ------------------------------------------ initial versioned rule pack
    # Seed rows via raw SQL text: offline `--sql` output streams raw text
    # verbatim (no literal-bind rendering), and the explicit `::jsonb` cast
    # stores the same JSON value online. Deterministic UUIDv5 ids.
    for i, rule in enumerate(INITIAL_RULES, start=1):
        _insert_rule(i, rule)


def downgrade() -> None:
    op.drop_index("ix_risk_events_company_id", table_name="risk_events")
    op.drop_index("ix_risk_events_tenant_id", table_name="risk_events")
    op.drop_table("risk_events")

    op.drop_index("ix_findings_rule_id", table_name="findings")
    op.drop_index("ix_findings_company_id", table_name="findings")
    op.drop_index("ix_findings_tenant_id", table_name="findings")
    op.drop_table("findings")

    op.drop_index("ix_reconciliation_results_status", table_name="reconciliation_results")
    op.drop_index(
        "ix_reconciliation_results_mydata_record_id", table_name="reconciliation_results"
    )
    op.drop_index("ix_reconciliation_results_invoice_id", table_name="reconciliation_results")
    op.drop_index("ix_reconciliation_results_run_id", table_name="reconciliation_results")
    op.drop_index("ix_reconciliation_results_company_id", table_name="reconciliation_results")
    op.drop_index("ix_reconciliation_results_tenant_id", table_name="reconciliation_results")
    op.drop_table("reconciliation_results")

    op.drop_index("ix_reconciliation_runs_company_id", table_name="reconciliation_runs")
    op.drop_index("ix_reconciliation_runs_tenant_id", table_name="reconciliation_runs")
    op.drop_table("reconciliation_runs")

    op.drop_index("ix_rules_code", table_name="rules")
    op.drop_table("rules")


def _uuid(index: int) -> str:
    """Deterministic UUIDv4-shaped value for rule seed rows (stable doubles)."""
    import uuid as _uuid_module

    return str(_uuid_module.uuid5(_uuid_module.NAMESPACE_OID, f"encomm-rule-{index}"))


def _insert_rule(index: int, rule: dict) -> None:
    """Insert ONE versioned rule row as raw SQL text.

    Values are static (from INITIAL_RULES above) — always single-quote
    escaped before inlining. `config` is emitted as an explicit `::jsonb`
    cast so offline `--sql` output stays renderable while the online path
    stores the exact same JSON value; empty configs seed NULL (equivalent to
    {} for resolver_defaults()).
    """
    config = json.dumps(rule["config"]) if rule["config"] else None
    config_sql = "NULL" if config is None else f"'{config}'::jsonb"
    name = rule["name"].replace("'", "''")
    description = rule["description"].replace("'", "''")
    op.execute(
        sa.text(
            "INSERT INTO rules "
            "(id, code, name, description, category, severity, enabled, "
            "version, effective_from, effective_to, config) VALUES "
            f"('{_uuid(index)}', '{rule['code']}', '{name}', '{description}', "
            f"'{rule['category']}', '{rule['severity']}', true, 1, "
            f"DATE '2026-01-01', NULL, {config_sql})"
        )
    )