"""Tenant-scoped repositories for audit, idempotency, and usage persistence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.api import UsageRecordInput
from tradeshock_database.models import AuditEventModel, IdempotencyKeyModel, UsageRecordModel
from tradeshock_domain.errors import IdempotencyConflictError


@dataclass(frozen=True, slots=True)
class IdempotencyResult:
    """Outcome of acquiring a tenant-scoped idempotency key."""

    is_replay: bool
    record: IdempotencyKeyModel


class TenantScopedRepository:
    """Base repository enforcing explicit non-null tenant context."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    @property
    def tenant_id(self) -> UUID:
        """Return the active tenant ID for this repository scope."""
        return self._tenant_id


class AuditRepository:
    """Append-oriented writer and tenant-scoped reader for audit events."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        event_type: str,
        outcome: str,
        correlation_id: str,
        tenant_id: UUID | None = None,
        actor_user_id: UUID | None = None,
        payload_hash: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEventModel:
        """Append an audit event without committing caller transaction."""
        event = AuditEventModel(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id,
            payload_hash=payload_hash,
            event_metadata=metadata or {},
        )
        self._session.add(event)
        await self._session.flush()
        return event

    async def list_for_tenant(self, tenant_id: UUID, *, limit: int = 50) -> list[AuditEventModel]:
        """Return recent audit events strictly scoped to ``tenant_id``."""
        stmt = (
            select(AuditEventModel)
            .where(AuditEventModel.tenant_id == tenant_id)
            .order_by(AuditEventModel.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())


class IdempotencyRepository(TenantScopedRepository):
    """Acquire and finalize tenant-scoped idempotency keys safely."""

    async def acquire(
        self,
        *,
        scope: str,
        key: str,
        request_hash: str,
        ttl_seconds: int = 86400,
    ) -> IdempotencyResult:
        """Reserve ``(tenant_id, scope, key)`` or return existing matching record."""
        existing = await self._get(scope=scope, key=key)
        if existing is not None:
            if existing.request_hash != request_hash:
                raise IdempotencyConflictError(
                    "Idempotency key was already used with a different request payload."
                )
            return IdempotencyResult(is_replay=True, record=existing)

        record = IdempotencyKeyModel(
            tenant_id=self._tenant_id,
            scope=scope,
            key=key,
            request_hash=request_hash,
            status="in_progress",
            expires_at=datetime.now(UTC) + timedelta(seconds=ttl_seconds),
        )
        try:
            async with self._session.begin_nested():
                self._session.add(record)
                await self._session.flush()
        except IntegrityError:
            raced = await self._get(scope=scope, key=key)
            if raced is None:
                raise
            if raced.request_hash != request_hash:
                raise IdempotencyConflictError(
                    "Idempotency key was already used with a different request payload."
                ) from None
            return IdempotencyResult(is_replay=True, record=raced)

        return IdempotencyResult(is_replay=False, record=record)

    async def complete(
        self,
        record: IdempotencyKeyModel,
        *,
        status_code: int,
        response_body: dict[str, Any],
    ) -> None:
        """Mark an idempotency record completed with its replayable response."""
        record.status = "completed"
        record.response_status_code = status_code
        record.response_body = response_body
        await self._session.flush()

    async def _get(self, *, scope: str, key: str) -> IdempotencyKeyModel | None:
        stmt = select(IdempotencyKeyModel).where(
            IdempotencyKeyModel.tenant_id == self._tenant_id,
            IdempotencyKeyModel.scope == scope,
            IdempotencyKeyModel.key == key,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()


class UsageRepository:
    """Persist and query non-float LLM/embedding usage records."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(self, item: UsageRecordInput) -> UsageRecordModel:
        """Insert a usage accounting row."""
        row = UsageRecordModel(
            tenant_id=item.tenant_id,
            correlation_id=item.correlation_id,
            provider=item.provider,
            model=item.model,
            operation=item.operation,
            input_tokens=item.input_tokens,
            output_tokens=item.output_tokens,
            estimated_cost_usd=item.estimated_cost_usd,
            latency_ms=item.latency_ms,
            status=item.status,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_for_tenant(self, tenant_id: UUID, *, limit: int = 100) -> list[UsageRecordModel]:
        """Return usage records strictly scoped to ``tenant_id``."""
        stmt = (
            select(UsageRecordModel)
            .where(UsageRecordModel.tenant_id == tenant_id)
            .order_by(UsageRecordModel.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
