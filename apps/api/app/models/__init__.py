"""Model registry — importing this module registers every table on Base.metadata
(used by Alembic autogenerate and tests)."""

from app.db.base import Base
from app.models.company import ClientCompany
from app.models.finding import Finding
from app.models.import_batch import ImportBatch
from app.models.invoice import Invoice
from app.models.mydata_record import MyDataRecord
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.risk import RiskEvent
from app.models.rule import Rule
from app.models.tenant import Tenant
from app.models.transaction import AccountingTransaction
from app.models.user import User

__all__ = [
    "AccountingTransaction",
    "Base",
    "ClientCompany",
    "Finding",
    "ImportBatch",
    "Invoice",
    "MyDataRecord",
    "ReconciliationResult",
    "ReconciliationRun",
    "RiskEvent",
    "Rule",
    "Tenant",
    "User",
]