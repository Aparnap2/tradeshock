"""Governed HTTP action dispatch outbox, read-back verification, and stale recovery."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.services_lifecycle import advance_investigation_for_verification
from tradeshock_contracts.config import AppSettings
from tradeshock_database.lifecycle_models import ActionDispatchModel, ActionRequestModel
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.errors import ConflictError
from tradeshock_domain.idempotency import compute_payload_hash
from tradeshock_domain.policies import verify_approval_binding

_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
_DISPATCH_LEASE_SECONDS = 120


def _ensure_dispatch_enabled(settings: AppSettings) -> str:
    if not settings.action_dispatch_enabled or not settings.action_receiver_base_url:
        raise ConflictError(
            "Live action dispatch is disabled. Configure ACTION_DISPATCH_ENABLED=true and "
            "ACTION_RECEIVER_BASE_URL to dispatch approved actions."
        )
    return settings.action_receiver_base_url.rstrip("/")


def _auth_headers(
    settings: AppSettings, *, idempotency_key: str, correlation_id: str
) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Idempotency-Key": idempotency_key,
        "X-Correlation-ID": correlation_id,
    }
    if settings.action_receiver_token is not None:
        headers["Authorization"] = f"Bearer {settings.action_receiver_token.get_secret_value()}"
    return headers


async def _get_or_create_dispatch(
    session: AsyncSession,
    action: ActionRequestModel,
    *,
    target_url: str,
) -> ActionDispatchModel:
    existing = (
        await session.execute(
            select(ActionDispatchModel).where(
                ActionDispatchModel.tenant_id == action.tenant_id,
                ActionDispatchModel.idempotency_key == action.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    dispatch = ActionDispatchModel(
        id=uuid4(),
        tenant_id=action.tenant_id,
        action_id=action.id,
        idempotency_key=action.idempotency_key,
        target_url=target_url,
        payload_hash=action.payload_hash,
        status="pending",
    )
    try:
        async with session.begin_nested():
            session.add(dispatch)
            await session.flush()
    except IntegrityError:
        raced = (
            await session.execute(
                select(ActionDispatchModel).where(
                    ActionDispatchModel.tenant_id == action.tenant_id,
                    ActionDispatchModel.idempotency_key == action.idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if raced is None:
            raise
        return raced
    return dispatch


async def _post_and_read_back(
    *,
    client: httpx.AsyncClient,
    settings: AppSettings,
    base_url: str,
    action: ActionRequestModel,
    effective_payload: dict[str, Any],
    correlation_id: str,
) -> tuple[int | None, str | None, dict[str, Any], dict[str, Any] | None, str | None]:
    """POST delivery with bounded retries, then independently GET to verify receipt + hash."""
    post_url = f"{base_url}/deliveries"
    get_url = f"{base_url}/deliveries/{quote(action.idempotency_key, safe='')}"
    headers = _auth_headers(
        settings, idempotency_key=action.idempotency_key, correlation_id=correlation_id
    )
    body = {
        "idempotency_key": action.idempotency_key,
        "action_type": action.action_type,
        "payload_hash": action.payload_hash,
        "payload": effective_payload,
        "correlation_id": correlation_id,
    }
    attempts = max(1, settings.action_dispatch_max_retries + 1)
    last_status: int | None = None
    last_error: str | None = None
    post_json: dict[str, Any] = {}

    for attempt in range(attempts):
        try:
            resp = await client.post(
                post_url,
                headers=headers,
                json=body,
                timeout=settings.action_dispatch_timeout_seconds,
            )
            last_status = resp.status_code
            if resp.status_code in _RETRYABLE_STATUSES and attempt < attempts - 1:
                await asyncio.sleep(0.05 * (attempt + 1))
                continue
            if resp.status_code >= 400:
                return last_status, None, {}, None, f"receiver_http_{resp.status_code}"
            post_json = dict(resp.json())
            last_error = None
            break
        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
            last_error = f"receiver_network_error:{type(exc).__name__}"
            if attempt < attempts - 1:
                await asyncio.sleep(0.05 * (attempt + 1))
                continue
            return last_status, None, {}, None, last_error
        except ValueError:
            return last_status, None, {}, None, "receiver_invalid_json"

    receipt_id = str(post_json["receipt_id"]) if post_json.get("receipt_id") else None
    if not receipt_id or post_json.get("payload_hash") != action.approved_payload_hash:
        return last_status, receipt_id, post_json, None, "post_receipt_mismatch"

    try:
        read_resp = await client.get(
            get_url,
            headers=headers,
            timeout=settings.action_dispatch_timeout_seconds,
        )
        if read_resp.status_code != 200:
            return (
                read_resp.status_code,
                receipt_id,
                post_json,
                None,
                f"readback_http_{read_resp.status_code}",
            )
        read_json = dict(read_resp.json())
    except (httpx.HTTPError, ValueError) as exc:
        return last_status, receipt_id, post_json, None, f"readback_error:{type(exc).__name__}"

    return last_status, receipt_id, post_json, read_json, None


async def dispatch_approved_action(
    session: AsyncSession,
    settings: AppSettings,
    action: ActionRequestModel,
    *,
    effective_payload: dict[str, Any],
    correlation_id: str,
    actor_user_id: UUID | None = None,
    worker_id: str = "api",
    client: httpx.AsyncClient | None = None,
) -> ActionDispatchModel:
    """Dispatch an approved action through the idempotent outbox with read-back verification."""
    base_url = _ensure_dispatch_enabled(settings)
    post_url = f"{base_url}/deliveries"

    dispatch = await _get_or_create_dispatch(session, action, target_url=post_url)
    if dispatch.status == "verified" and action.verification_status == "verified":
        return dispatch

    now = datetime.now(UTC)
    dispatch.status = "dispatching"
    dispatch.attempts += 1
    dispatch.lease_owner = worker_id
    dispatch.lease_expires_at = now + timedelta(seconds=_DISPATCH_LEASE_SECONDS)
    dispatch.updated_at = now
    await session.flush()

    if client is not None:
        status_code, receipt_id, post_json, read_json, err = await _post_and_read_back(
            client=client,
            settings=settings,
            base_url=base_url,
            action=action,
            effective_payload=effective_payload,
            correlation_id=correlation_id,
        )
    else:
        async with httpx.AsyncClient(timeout=settings.action_dispatch_timeout_seconds) as own:
            status_code, receipt_id, post_json, read_json, err = await _post_and_read_back(
                client=own,
                settings=settings,
                base_url=base_url,
                action=action,
                effective_payload=effective_payload,
                correlation_id=correlation_id,
            )

    finished = datetime.now(UTC)
    dispatch.last_status_code = status_code
    dispatch.receipt_id = receipt_id
    dispatch.response_json = post_json
    dispatch.dispatched_at = finished
    dispatch.updated_at = finished
    dispatch.lease_owner = None
    dispatch.lease_expires_at = None

    action.attempts += 1
    action.dry_run = False

    readback_ok = (
        err is None
        and read_json is not None
        and receipt_id is not None
        and read_json.get("receipt_id") == receipt_id
        and read_json.get("payload_hash") == action.approved_payload_hash
        and compute_payload_hash(effective_payload) == action.approved_payload_hash
    )

    if readback_ok:
        dispatch.status = "verified"
        dispatch.verified_at = finished
        dispatch.last_error = None
        action.execution_status = "executed"
        action.verification_status = "verified"
        action.last_error = None
        action.execution_result = {
            "mode": "http_receiver_dispatch",
            "action_type": action.action_type,
            "target_url": post_url,
            "receipt_id": receipt_id,
            "payload_hash": action.payload_hash,
            "executed_at": finished.isoformat(),
        }
        action.verification_evidence = {
            "verified_at": finished.isoformat(),
            "method": "receiver_read_back",
            "receipt_id": receipt_id,
            "hash_match": True,
            "external_side_effect": True,
        }
        await advance_investigation_for_verification(
            session, action, reason=f"receiver_read_back_verified:{receipt_id}"
        )
        await AuditRepository(session).record(
            event_type="action.executed_and_verified",
            outcome="success",
            correlation_id=correlation_id,
            tenant_id=action.tenant_id,
            actor_user_id=actor_user_id,
            payload_hash=action.payload_hash,
            metadata={
                "action_id": str(action.id),
                "mode": "http_receiver_dispatch",
                "receipt_id": receipt_id,
                "verified": True,
            },
        )
    else:
        reason = err or "readback_verification_mismatch"
        dispatch.status = "failed"
        dispatch.last_error = reason
        action.execution_status = "failed"
        action.verification_status = "failed"
        action.last_error = reason
        action.verification_evidence = {
            "verified_at": finished.isoformat(),
            "method": "receiver_read_back",
            "receipt_id": receipt_id,
            "hash_match": False,
            "reason": reason,
            "external_side_effect": False,
        }
        await AuditRepository(session).record(
            event_type="action.dispatch_failed",
            outcome="failure",
            correlation_id=correlation_id,
            tenant_id=action.tenant_id,
            actor_user_id=actor_user_id,
            payload_hash=action.payload_hash,
            metadata={
                "action_id": str(action.id),
                "reason": reason,
                "receipt_id": receipt_id,
                "status_code": status_code,
            },
        )

    await session.commit()
    return dispatch


async def recover_stale_dispatches(
    session: AsyncSession,
    settings: AppSettings,
    *,
    now: datetime | None = None,
    worker_id: str = "recovery-worker",
    client: httpx.AsyncClient | None = None,
) -> list[UUID]:
    """Re-dispatch stale pending/dispatching/sent outbox rows safely by idempotency key."""
    if not settings.action_dispatch_enabled or not settings.action_receiver_base_url:
        return []
    current = now or datetime.now(UTC)
    stmt = (
        select(ActionDispatchModel, ActionRequestModel)
        .join(ActionRequestModel, ActionRequestModel.id == ActionDispatchModel.action_id)
        .where(
            ActionDispatchModel.status.in_(["pending", "dispatching", "sent"]),
            or_(
                ActionDispatchModel.lease_expires_at.is_(None),
                ActionDispatchModel.lease_expires_at <= current,
            ),
        )
    )
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(of=ActionDispatchModel, skip_locked=True)

    pairs = (await session.execute(stmt)).all()
    recovered: list[UUID] = []
    for dispatch, action in pairs:
        try:
            verify_approval_binding(
                approval_status=action.approval_status,
                approved_payload_hash=action.approved_payload_hash or "",
                current_payload=action.payload,
                expires_at=action.approval_expires_at or current,
            )
        except Exception as exc:
            dispatch.status = "failed"
            dispatch.last_error = f"recovery_approval_invalid:{type(exc).__name__}"
            dispatch.lease_owner = None
            dispatch.lease_expires_at = None
            await session.commit()
            continue

        await dispatch_approved_action(
            session,
            settings,
            action,
            effective_payload=action.payload,
            correlation_id=f"recover-{dispatch.id}",
            worker_id=worker_id,
            client=client,
        )
        recovered.append(dispatch.id)
    return recovered
