"""Pure domain types, errors, RBAC, and identity ports."""

from tradeshock_domain.auth import (
    AuthContext,
    AuthenticatedUser,
    IdentityProvider,
    Role,
    SessionTokenPair,
    TenantMembership,
    has_permission,
    require_role,
)
from tradeshock_domain.errors import (
    AuthenticationError,
    AuthorizationError,
    BudgetExceededError,
    ConflictError,
    DomainError,
    ExternalProviderError,
    IdempotencyConflictError,
    NotFoundError,
    TenantIsolationError,
)
from tradeshock_domain.idempotency import compute_payload_hash, compute_token_hash

__all__ = [
    "AuthContext",
    "AuthenticatedUser",
    "AuthenticationError",
    "AuthorizationError",
    "BudgetExceededError",
    "ConflictError",
    "DomainError",
    "ExternalProviderError",
    "IdempotencyConflictError",
    "IdentityProvider",
    "NotFoundError",
    "Role",
    "SessionTokenPair",
    "TenantIsolationError",
    "TenantMembership",
    "compute_payload_hash",
    "compute_token_hash",
    "has_permission",
    "require_role",
]
