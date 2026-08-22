from __future__ import annotations

import pytest
from encomm_domain.enums import RiskLevel, TenantStatus, UserRole
from encomm_domain.risk import risk_level_for_score
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.models.company import ClientCompany
from app.models.tenant import Tenant
from app.models.user import User


async def _tenant(
    session, name: str = "Demo Accounting Office", tax_id: str = "099999999"
) -> Tenant:
    tenant = Tenant(name=name, tax_id=tax_id)
    session.add(tenant)
    await session.flush()
    return tenant


async def test_tenant_user_company_roundtrip(db_session) -> None:
    tenant = await _tenant(db_session)
    user = User(
        tenant_id=tenant.id,
        email="owner@demo.gr",
        full_name="Δοκιμαστικός Χρήστης",
        password_hash=hash_password("synthetic-pass-123"),
        role=UserRole.OWNER,
    )
    company = ClientCompany(
        tenant_id=tenant.id,
        external_id="ERP-0001",
        tax_id="099000001",
        legal_name="DEMO ΒΙΟΜΗΧΑΝΙΚΗ Α.Ε.",
        activity_codes=["10.11", "10.12"],
        risk_score=74,
        risk_level=risk_level_for_score(74),
    )
    db_session.add_all([user, company])
    await db_session.commit()

    stored_company = await db_session.get(ClientCompany, company.id)
    assert stored_company is not None
    assert stored_company.tax_id == "099000001"
    assert stored_company.tenant_id == tenant.id
    assert stored_company.activity_codes == ["10.11", "10.12"]
    assert stored_company.risk_level == RiskLevel.HIGH
    assert stored_company.risk_score == 74

    stored_user = await db_session.get(User, user.id)
    assert stored_user is not None
    assert stored_user.role == UserRole.OWNER
    assert stored_user.is_active is True
    assert stored_user.last_login_at is None

    stored_tenant = await db_session.get(Tenant, tenant.id)
    assert stored_tenant.status == TenantStatus.ACTIVE
    assert stored_tenant.timezone == "Europe/Athens"


async def test_uuids_are_assigned_by_default(db_session) -> None:
    tenant = await _tenant(db_session)
    assert str(tenant.id)  # uuid4 assigned on insert
    assert len(str(tenant.id)) == 36


async def test_email_unique_per_tenant(db_session) -> None:
    tenant_a = await _tenant(db_session, name="Office A", tax_id="099111111")
    tenant_b = await _tenant(db_session, name="Office B", tax_id="099222222")

    common_email = "same@address.gr"
    db_session.add(
        User(
            tenant_id=tenant_a.id,
            email=common_email,
            full_name="A",
            password_hash=hash_password("synthetic-pass-123"),
        )
    )
    db_session.add(
        User(
            tenant_id=tenant_b.id,
            email=common_email,
            full_name="B",
            password_hash=hash_password("synthetic-pass-123"),
        )
    )
    await db_session.commit()  # same mailbox in two tenants is legal

    db_session.add(
        User(
            tenant_id=tenant_a.id,
            email=common_email,
            full_name="A-duplicate",
            password_hash=hash_password("synthetic-pass-123"),
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_company_tax_id_unique_within_tenant(db_session) -> None:
    tenant = await _tenant(db_session)
    db_session.add(
        ClientCompany(tenant_id=tenant.id, tax_id="099000001", legal_name="A")
    )
    await db_session.commit()
    db_session.add(
        ClientCompany(tenant_id=tenant.id, tax_id="099000001", legal_name="A-duplicate")
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_no_plaintext_password_is_ever_stored(db_session) -> None:
    plaintext = "extremely-secret-42"
    tenant = await _tenant(db_session)
    user = User(
        tenant_id=tenant.id,
        email="owner@demo.gr",
        full_name="Χρήστης",
        password_hash=hash_password(plaintext),
    )
    db_session.add(user)
    await db_session.commit()
    stored = await db_session.get(User, user.id)
    assert stored is not None
    assert stored.password_hash != plaintext
    assert stored.password_hash.startswith("$argon2id$")