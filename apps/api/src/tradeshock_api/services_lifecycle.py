"""Persisted canonical lifecycle helpers for investigations and linked actions."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_database.lifecycle_models import (
    ActionRequestModel,
    InvestigationModel,
    RecommendationModel,
)
from tradeshock_domain.lifecycle import (
    LifecyclePhase,
    reopen_for_reassessment,
    transition,
)


def apply_phase(
    inv: InvestigationModel,
    target: LifecyclePhase,
    *,
    reason: str | None = None,
) -> LifecyclePhase:
    """Validate and apply a canonical phase transition to an investigation."""
    current = LifecyclePhase(inv.lifecycle_phase)
    if current is target:
        if reason is not None:
            inv.lifecycle_reason = reason
        return current
    applied = transition(current, target, reason=reason)
    inv.lifecycle_phase = applied.value
    inv.lifecycle_reason = reason
    inv.trace_log = [
        *inv.trace_log,
        {"step": f"lifecycle:{applied.value}", "reason": reason},
    ]
    return applied


def reopen_investigation_for_reassessment(
    inv: InvestigationModel, *, reason: str
) -> LifecyclePhase:
    """Reopen the persisted investigation at needs_more_evidence without duplicating it."""
    label = f"reassessment:{reason}"[:500]
    current = LifecyclePhase(inv.lifecycle_phase)
    target = reopen_for_reassessment(current, reason=label)
    inv.lifecycle_reason = label
    if current is not target:
        inv.lifecycle_phase = target.value
        inv.trace_log = [
            *inv.trace_log,
            {"step": f"lifecycle:{target.value}", "reason": label},
        ]
    return target


async def advance_investigation_phase(
    session: AsyncSession,
    tenant_id: UUID,
    investigation_id: UUID,
    target: LifecyclePhase,
    *,
    reason: str | None = None,
) -> LifecyclePhase | None:
    """Advance a tenant-scoped investigation when present; returns the resulting phase."""
    inv = (
        await session.execute(
            select(InvestigationModel).where(
                InvestigationModel.id == investigation_id,
                InvestigationModel.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if inv is None:
        return None
    return apply_phase(inv, target, reason=reason)


async def _investigation_for_action(
    session: AsyncSession, action: ActionRequestModel
) -> InvestigationModel | None:
    if action.recommendation_id is None:
        return None
    rec = (
        await session.execute(
            select(RecommendationModel).where(
                RecommendationModel.id == action.recommendation_id,
                RecommendationModel.tenant_id == action.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if rec is None:
        return None
    return (
        await session.execute(
            select(InvestigationModel).where(
                InvestigationModel.id == rec.investigation_id,
                InvestigationModel.tenant_id == action.tenant_id,
            )
        )
    ).scalar_one_or_none()


async def advance_investigation_for_approval(
    session: AsyncSession, action: ActionRequestModel
) -> LifecyclePhase | None:
    """Advance a linked investigation to approved when it is decision-ready."""
    inv = await _investigation_for_action(session, action)
    if inv is None:
        return None
    current = LifecyclePhase(inv.lifecycle_phase)
    if current is LifecyclePhase.DECISION_READY:
        return apply_phase(
            inv,
            LifecyclePhase.APPROVED,
            reason=f"action_approved:{action.id}",
        )
    return current


async def advance_investigation_for_verification(
    session: AsyncSession, action: ActionRequestModel, *, reason: str
) -> LifecyclePhase | None:
    """Advance a linked investigation through dispatch to verified after read-back."""
    inv = await _investigation_for_action(session, action)
    if inv is None:
        return None
    current = LifecyclePhase(inv.lifecycle_phase)
    if current is LifecyclePhase.DECISION_READY:
        apply_phase(inv, LifecyclePhase.APPROVED, reason=f"action_approved:{action.id}")
        current = LifecyclePhase.APPROVED
    if current is LifecyclePhase.APPROVED:
        apply_phase(inv, LifecyclePhase.DISPATCHED, reason=reason)
        current = LifecyclePhase.DISPATCHED
    if current in {LifecyclePhase.DISPATCHED, LifecyclePhase.VERIFIED}:
        return apply_phase(inv, LifecyclePhase.VERIFIED, reason=reason)
    return current
