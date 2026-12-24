"""Authentication, RBAC, and replaceable IdentityProvider port definitions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from tradeshock_domain.errors import AuthorizationError


class Role(StrEnum):
    """Tenant-scoped RBAC roles."""

    OWNER = "owner"
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


ROLE_RANK: dict[Role, int] = {
    Role.VIEWER: 10,
    Role.ANALYST: 20,
    Role.ADMIN: 30,
    Role.OWNER: 40,
}


@dataclass(frozen=True, slots=True)
class TenantMembership:
    """User membership in a tenant with role."""

    tenant_id: UUID
    tenant_name: str
    role: Role


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Non-sensitive authenticated user view."""

    user_id: UUID
    email: str
    display_name: str
    membership: TenantMembership


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Immutable security context resolved strictly from server-side credentials."""

    user_id: UUID
    email: str
    tenant_id: UUID
    tenant_name: str
    role: Role
    session_id: UUID
    correlation_id: str
    display_name: str = ""


@dataclass(frozen=True, slots=True)
class SessionTokenPair:
    """Opaque session token and short-lived access token returned on login."""

    session_id: UUID
    session_token: str
    session_expires_at: datetime
    access_token: str
    access_expires_at: datetime
    user: AuthenticatedUser


def has_permission(role: Role, minimum_role: Role) -> bool:
    """Return True when ``role`` meets or exceeds ``minimum_role``."""
    return ROLE_RANK[role] >= ROLE_RANK[minimum_role]


def require_role(ctx: AuthContext, minimum_role: Role) -> None:
    """Raise AuthorizationError if ``ctx.role`` is below ``minimum_role``."""
    if not has_permission(ctx.role, minimum_role):
        raise AuthorizationError(
            f"Role '{ctx.role.value}' lacks required permission '{minimum_role.value}'."
        )


class IdentityProvider(Protocol):
    """Replaceable identity-provider port (local Argon2id MVP, OIDC later)."""

    async def authenticate_password(
        self,
        *,
        email: str,
        password: str,
        correlation_id: str,
        ip_address: str | None = None,
    ) -> SessionTokenPair:
        """Verify credentials and issue a new session/token pair."""
        ...

    async def resolve_session(
        self,
        *,
        session_token: str,
        correlation_id: str,
    ) -> AuthContext:
        """Resolve an opaque session token to an immutable AuthContext."""
        ...

    async def resolve_access_token(
        self,
        *,
        access_token: str,
        correlation_id: str,
    ) -> AuthContext:
        """Resolve a short-lived bearer access token to an immutable AuthContext."""
        ...

    async def revoke_session(
        self,
        *,
        session_id: UUID,
        tenant_id: UUID,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> None:
        """Revoke an active session within the actor's tenant."""
        ...
