"""Tenant — an accounting office. The root of all multi-tenancy.

Every business record in the system carries (directly or indirectly) a
tenant_id; cross-tenant access is prevented by design at every layer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from encomm_domain.conventions import DEFAULT_TIMEZONE
from encomm_domain.enums import TenantStatus
from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.company import ClientCompany
    from app.models.user import User


class Tenant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    tax_id: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    country: Mapped[str] = mapped_column(String(2), nullable=False, default="GR")
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default=DEFAULT_TIMEZONE
    )
    status: Mapped[TenantStatus] = mapped_column(
        Enum(TenantStatus, name="tenant_status", native_enum=False, length=20),
        nullable=False,
        default=TenantStatus.ACTIVE,
    )

    users: Mapped[list[User]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    companies: Mapped[list[ClientCompany]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )