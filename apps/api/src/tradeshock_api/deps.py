"""FastAPI dependencies for DB sessions, authentication, and RBAC."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_agent_runtime.embeddings import EmbeddingBackend
from tradeshock_api.auth import LocalAuthProvider
from tradeshock_api.observability import correlation_id_var, tenant_id_var
from tradeshock_contracts.config import AppSettings
from tradeshock_database.repositories import AuditRepository
from tradeshock_database.session import DatabaseHandle
from tradeshock_domain.auth import AuthContext, Role, has_permission
from tradeshock_domain.errors import AuthenticationError, AuthorizationError


def get_settings(request: Request) -> AppSettings:
    """Retrieve validated AppSettings attached to app state."""
    return request.app.state.settings  # type: ignore[no-any-return]


def get_db_handle(request: Request) -> DatabaseHandle:
    """Retrieve DatabaseHandle attached to app state."""
    return request.app.state.db_handle  # type: ignore[no-any-return]


def get_embedding_backend(request: Request) -> EmbeddingBackend:
    """Retrieve the configured embedding backend attached to app state."""
    return request.app.state.embedding_backend  # type: ignore[no-any-return]


async def get_db_session(
    handle: Annotated[DatabaseHandle, Depends(get_db_handle)],
) -> AsyncIterator[AsyncSession]:
    """Yield an async SQLAlchemy session scoped to one request."""
    async with handle.session_factory() as session:
        yield session


async def get_auth_context(
    request: Request,
    settings: Annotated[AppSettings, Depends(get_settings)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthContext:
    """Resolve AuthContext strictly from cookie or short-lived Bearer token."""
    correlation_id = correlation_id_var.get()
    provider = LocalAuthProvider(session, settings)

    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()
        ctx = await provider.resolve_access_token(
            access_token=token,
            correlation_id=correlation_id,
        )
    else:
        cookie_token = request.cookies.get(settings.session_cookie_name)
        if not cookie_token:
            raise AuthenticationError("Authentication required.")
        ctx = await provider.resolve_session(
            session_token=cookie_token,
            correlation_id=correlation_id,
        )

    tenant_id_var.set(str(ctx.tenant_id))
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :tid, true)"),
            {"tid": str(ctx.tenant_id)},
        )
    return ctx


def require_min_role(
    minimum_role: Role,
) -> Callable[..., Coroutine[Any, Any, AuthContext]]:
    """Dependency enforcing tenant RBAC and auditing access denials."""

    async def _dependency(
        ctx: Annotated[AuthContext, Depends(get_auth_context)],
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> AuthContext:
        if not has_permission(ctx.role, minimum_role):
            audit = AuditRepository(session)
            await audit.record(
                event_type="auth.access_denied",
                outcome="failure",
                correlation_id=ctx.correlation_id,
                tenant_id=ctx.tenant_id,
                actor_user_id=ctx.user_id,
                metadata={"role": ctx.role.value, "required_role": minimum_role.value},
            )
            await session.commit()
            raise AuthorizationError("Insufficient role permissions.")
        return ctx

    return _dependency
