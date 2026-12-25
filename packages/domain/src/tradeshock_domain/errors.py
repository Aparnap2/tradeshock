"""Domain exception hierarchy (typed errors, no silent swallowing)."""

from __future__ import annotations


class DomainError(Exception):
    """Base error for all TradeShock domain failures."""

    code: str = "domain_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class AuthenticationError(DomainError):
    """Raised when credentials or sessions are missing, invalid, expired, or revoked."""

    code = "authentication_failed"


class AuthorizationError(DomainError):
    """Raised when an authenticated actor lacks required permissions."""

    code = "authorization_denied"


class TenantIsolationError(AuthorizationError):
    """Raised when an actor attempts to access or spoof another tenant's scope."""

    code = "tenant_isolation_violation"


class NotFoundError(DomainError):
    """Raised when a tenant-scoped resource does not exist."""

    code = "not_found"


class ConflictError(DomainError):
    """Raised when an operation conflicts with existing state."""

    code = "conflict"


class ValidationError(DomainError):
    """Raised when domain input fails deterministic validation."""

    code = "validation_failed"


class IdempotencyConflictError(ConflictError):
    """Raised when an idempotency key is reused with a different request payload."""

    code = "idempotency_payload_mismatch"


class BudgetExceededError(DomainError):
    """Raised before dispatching an operation exceeding its configured budget."""

    code = "budget_exceeded"


class ExternalProviderError(DomainError):
    """Raised when an external LLM, embedding, or HTTP provider call fails."""

    code = "external_provider_error"
