"""Phase 2A ingestion models: import_batches, invoices, mydata_records,
accounting_transactions.

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-22 06:00:00 (+00:00)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ---------------------------------------------------------- import_batches
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "processing",
                "completed",
                "completed_with_errors",
                "failed",
                name="import_batch_status",
                native_enum=False,
                length=21,
            ),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("imported_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rejected_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_import_batches"),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_import_batches_tenant_id_tenants",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_import_batches_tenant_id", "import_batches", ["tenant_id"])

    # ---------------------------------------------------------------- invoices
    op.create_table(
        "invoices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_external_id", sa.String(length=100), nullable=True),
        sa.Column("raw_payload", JSONB(), nullable=True),
        sa.Column("raw_payload_checksum", sa.String(length=64), nullable=True),
        sa.Column("import_batch_id", sa.Uuid(), nullable=True),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("mark", sa.String(length=64), nullable=True),
        sa.Column("uid", sa.String(length=64), nullable=True),
        sa.Column("issuer_tax_id", sa.String(length=20), nullable=False),
        sa.Column("receiver_tax_id", sa.String(length=20), nullable=False),
        sa.Column("invoice_type", sa.String(length=100), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("net_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("vat_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("gross_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column(
            "currency", sa.String(length=3), nullable=False, server_default=sa.text("'EUR'")
        ),
        sa.Column("classification_code", sa.String(length=10), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_invoices"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name="fk_invoices_tenant_id_tenants",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_invoices_company_id_client_companies", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id"], ["import_batches.id"],
            name="fk_invoices_import_batch_id_import_batches", ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "tenant_id", "source", "source_external_id",
            name="uq_invoices_tenant_source_external",
        ),
    )
    op.create_index("ix_invoices_tenant_id", "invoices", ["tenant_id"])
    op.create_index("ix_invoices_company_id", "invoices", ["company_id"])
    op.create_index("ix_invoices_import_batch_id", "invoices", ["import_batch_id"])
    op.create_index("ix_invoices_mark", "invoices", ["mark"])

    # ---------------------------------------------------------- mydata_records
    op.create_table(
        "mydata_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_external_id", sa.String(length=100), nullable=True),
        sa.Column("raw_payload", JSONB(), nullable=True),
        sa.Column("raw_payload_checksum", sa.String(length=64), nullable=True),
        sa.Column("import_batch_id", sa.Uuid(), nullable=True),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("mark", sa.String(length=64), nullable=False),
        sa.Column("uid", sa.String(length=64), nullable=True),
        sa.Column("record_type", sa.String(length=100), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("issuer_tax_id", sa.String(length=20), nullable=False),
        sa.Column("receiver_tax_id", sa.String(length=20), nullable=False),
        sa.Column("net_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("vat_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("gross_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("classification", sa.String(length=10), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_mydata_records"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name="fk_mydata_records_tenant_id_tenants",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_mydata_records_company_id_client_companies", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id"], ["import_batches.id"],
            name="fk_mydata_records_import_batch_id_import_batches", ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "tenant_id", "source", "mark",
            name="uq_mydata_records_tenant_source_mark",
        ),
    )
    op.create_index("ix_mydata_records_tenant_id", "mydata_records", ["tenant_id"])
    op.create_index("ix_mydata_records_company_id", "mydata_records", ["company_id"])
    op.create_index(
        "ix_mydata_records_import_batch_id", "mydata_records", ["import_batch_id"]
    )
    op.create_index("ix_mydata_records_mark", "mydata_records", ["mark"])

    # -------------------------------------------------- accounting_transactions
    op.create_table(
        "accounting_transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_external_id", sa.String(length=100), nullable=True),
        sa.Column("raw_payload", JSONB(), nullable=True),
        sa.Column("raw_payload_checksum", sa.String(length=64), nullable=True),
        sa.Column("import_batch_id", sa.Uuid(), nullable=True),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("transaction_type", sa.String(length=100), nullable=False),
        sa.Column("transaction_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("vat_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("counterparty_tax_id", sa.String(length=20), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("reference", sa.String(length=200), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_accounting_transactions"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"],
            name="fk_accounting_transactions_tenant_id_tenants", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["client_companies.id"],
            name="fk_accounting_transactions_company_id_client_companies",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id"], ["import_batches.id"],
            name="fk_accounting_transactions_import_batch_id_import_batches",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "tenant_id", "source", "source_external_id",
            name="uq_accounting_transactions_tenant_source_external",
        ),
    )
    op.create_index(
        "ix_accounting_transactions_tenant_id", "accounting_transactions", ["tenant_id"]
    )
    op.create_index(
        "ix_accounting_transactions_company_id", "accounting_transactions", ["company_id"]
    )
    op.create_index(
        "ix_accounting_transactions_import_batch_id",
        "accounting_transactions",
        ["import_batch_id"],
    )
    op.create_index(
        "ix_accounting_transactions_transaction_date",
        "accounting_transactions",
        ["transaction_date"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_accounting_transactions_transaction_date",
        table_name="accounting_transactions",
    )
    op.drop_index(
        "ix_accounting_transactions_import_batch_id",
        table_name="accounting_transactions",
    )
    op.drop_index(
        "ix_accounting_transactions_company_id", table_name="accounting_transactions"
    )
    op.drop_index(
        "ix_accounting_transactions_tenant_id", table_name="accounting_transactions"
    )
    op.drop_table("accounting_transactions")

    op.drop_index("ix_mydata_records_mark", table_name="mydata_records")
    op.drop_index("ix_mydata_records_import_batch_id", table_name="mydata_records")
    op.drop_index("ix_mydata_records_company_id", table_name="mydata_records")
    op.drop_index("ix_mydata_records_tenant_id", table_name="mydata_records")
    op.drop_table("mydata_records")

    op.drop_index("ix_invoices_mark", table_name="invoices")
    op.drop_index("ix_invoices_import_batch_id", table_name="invoices")
    op.drop_index("ix_invoices_company_id", table_name="invoices")
    op.drop_index("ix_invoices_tenant_id", table_name="invoices")
    op.drop_table("invoices")

    op.drop_index("ix_import_batches_tenant_id", table_name="import_batches")
    op.drop_table("import_batches")