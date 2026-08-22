"""ClientCompany — a business monitored by a tenant (accounting office).

Digital Twin, reconciliation, findings and risk all hang off this record.
`risk_score` / `audit_readiness_score` are deterministic 0..100 values
(blueprint §13 / §14); their derivation is implemented in later phases.
`activity_codes` is stored as JSON (JSONB on PostgreSQL).
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from encomm_domain.enums import CompanyStatus, RiskLevel
from sqlalchemy import JSON, CheckConstraint, Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant


class ClientCompany(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "client_companies"
    __table_args__ = (
        UniqueConstraint("tenant_id", "tax_id", name="uq_client_companies_tenant_tax_id"),
        CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100", name="risk_score_range"
        ),
        CheckConstraint(
            "audit_readiness_score >= 0 AND audit_readiness_score <= 100",
            name="readiness_range",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Identifier as seen by the source ERP — never the system-of-record ID.
    external_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    tax_id: Mapped[str] = mapped_column(String(20), nullable=False)
    legal_name: Mapped[str] = mapped_column(String(300), nullable=False)
    trade_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    legal_form: Mapped[str | None] = mapped_column(String(100), nullable=True)
    activity_codes: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True, default=list
    )
    vat_regime: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tax_office: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[CompanyStatus] = mapped_column(
        Enum(CompanyStatus, name="company_status", native_enum=False, length=20),
        nullable=False,
        default=CompanyStatus.ACTIVE,
    )
    risk_level: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel, name="risk_level", native_enum=False, length=20),
        nullable=False,
        default=RiskLevel.HEALTHY,
    )
    risk_score: Mapped[int] = mapped_column(default=0, nullable=False)
    audit_readiness_score: Mapped[int | None] = mapped_column(nullable=True)

    tenant: Mapped[Tenant] = relationship(back_populates="companies")