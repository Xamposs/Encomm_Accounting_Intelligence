"""Phase 1 foundation: tenants, users, client_companies.

Revision ID: 0001
Revises:
Create Date: 2026-08-22 00:00:00 (+00:00)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ---------------------------------------------------------------- tenants
    op.create_table(
        "tenants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("tax_id", sa.String(length=20), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False, server_default=sa.text("'GR'")),
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'Europe/Athens'"),
        ),
        sa.Column(
            "status",
            sa.Enum("active", "suspended", name="tenant_status", native_enum=False, length=20),
            nullable=False,
            server_default=sa.text("'active'"),
        ),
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
        sa.PrimaryKeyConstraint("id", name="pk_tenants"),
        sa.UniqueConstraint("tax_id", name="uq_tenants_tax_id"),
    )
    op.create_index("ix_tenants_name", "tenants", ["name"])

    # ------------------------------------------------------------------ users
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "owner",
                "manager",
                "accountant",
                "reviewer",
                "viewer",
                "system",
                name="user_role",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            server_default=sa.text("'viewer'"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name="fk_users_tenant_id_tenants", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("email", "tenant_id", name="uq_users_email_tenant"),
    )
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"])
    op.create_index("ix_users_email", "users", ["email"])

    # -------------------------------------------------------- client_companies
    op.create_table(
        "client_companies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("external_id", sa.String(length=100), nullable=True),
        sa.Column("tax_id", sa.String(length=20), nullable=False),
        sa.Column("legal_name", sa.String(length=300), nullable=False),
        sa.Column("trade_name", sa.String(length=300), nullable=True),
        sa.Column("legal_form", sa.String(length=100), nullable=True),
        sa.Column("activity_codes", JSONB(), nullable=True),
        sa.Column("vat_regime", sa.String(length=50), nullable=True),
        sa.Column("tax_office", sa.String(length=200), nullable=True),
        sa.Column(
            "status",
            sa.Enum("active", "inactive", name="company_status", native_enum=False, length=20),
            nullable=False,
            server_default=sa.text("'active'"),
        ),
        sa.Column(
            "risk_level",
            sa.Enum("healthy", "attention", "high", "critical", name="risk_level", native_enum=False, length=20),
            nullable=False,
            server_default=sa.text("'healthy'"),
        ),
        sa.Column("risk_score", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("audit_readiness_score", sa.Integer(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_client_companies"),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_client_companies_tenant_id_tenants",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("tenant_id", "tax_id", name="uq_client_companies_tenant_tax_id"),
        sa.CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100", name="risk_score_range"
        ),
        sa.CheckConstraint(
            "audit_readiness_score >= 0 AND audit_readiness_score <= 100",
            name="readiness_range",
        ),
    )
    op.create_index("ix_client_companies_tenant_id", "client_companies", ["tenant_id"])
    op.create_index("ix_client_companies_external_id", "client_companies", ["external_id"])


def downgrade() -> None:
    op.drop_index("ix_client_companies_external_id", table_name="client_companies")
    op.drop_index("ix_client_companies_tenant_id", table_name="client_companies")
    op.drop_table("client_companies")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_tenant_id", table_name="users")
    op.drop_table("users")
    op.drop_index("ix_tenants_name", table_name="tenants")
    op.drop_table("tenants")