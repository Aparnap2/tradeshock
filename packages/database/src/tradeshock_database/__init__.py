"""SQLAlchemy 2 database engine, models, and tenant-scoped repositories."""

from tradeshock_database.models import (
    AuditEventModel,
    Base,
    IdempotencyKeyModel,
    MembershipModel,
    SessionModel,
    TenantModel,
    UsageRecordModel,
    UserModel,
)
from tradeshock_database.repositories import (
    AuditRepository,
    IdempotencyRepository,
    IdempotencyResult,
    TenantScopedRepository,
    UsageRepository,
)
from tradeshock_database.session import (
    DatabaseHandle,
    check_database_readiness,
    create_database_handle,
)

__all__ = [
    "AuditEventModel",
    "AuditRepository",
    "Base",
    "DatabaseHandle",
    "IdempotencyKeyModel",
    "IdempotencyRepository",
    "IdempotencyResult",
    "MembershipModel",
    "SessionModel",
    "TenantModel",
    "TenantScopedRepository",
    "UsageRecordModel",
    "UsageRepository",
    "UserModel",
    "check_database_readiness",
    "create_database_handle",
]
