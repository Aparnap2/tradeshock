"""Pure canonical disruption investigation lifecycle transitions."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from tradeshock_domain.errors import ValidationError


class LifecyclePhase(StrEnum):
    """Persisted lifecycle phases for supplier disruption investigations."""

    DETECTED = "detected"
    CORROBORATED = "corroborated"
    EXPOSURE_SCOPED = "exposure_scoped"
    STOCKOUT_SCORED = "stockout_scored"
    INVESTIGATED = "investigated"
    DECISION_READY = "decision_ready"
    APPROVED = "approved"
    DISPATCHED = "dispatched"
    VERIFIED = "verified"
    NEEDS_MORE_EVIDENCE = "needs_more_evidence"
    CLOSED_NO_EXPOSURE = "closed_no_exposure"
    FAILED = "failed"


class LifecycleTransitionError(ValidationError):
    """Raised when a lifecycle transition is not permitted by the canonical graph."""

    code = "invalid_lifecycle_transition"


HAPPY_PATH: tuple[LifecyclePhase, ...] = (
    LifecyclePhase.DETECTED,
    LifecyclePhase.CORROBORATED,
    LifecyclePhase.EXPOSURE_SCOPED,
    LifecyclePhase.STOCKOUT_SCORED,
    LifecyclePhase.INVESTIGATED,
    LifecyclePhase.DECISION_READY,
    LifecyclePhase.APPROVED,
    LifecyclePhase.DISPATCHED,
    LifecyclePhase.VERIFIED,
)

TERMINAL_PHASES: frozenset[LifecyclePhase] = frozenset(
    {LifecyclePhase.VERIFIED, LifecyclePhase.CLOSED_NO_EXPOSURE, LifecyclePhase.FAILED}
)

# Settlement/branch phases must always carry an explainable reason.
REASON_REQUIRED_PHASES: frozenset[LifecyclePhase] = frozenset(
    {
        LifecyclePhase.DECISION_READY,
        LifecyclePhase.NEEDS_MORE_EVIDENCE,
        LifecyclePhase.CLOSED_NO_EXPOSURE,
        LifecyclePhase.FAILED,
    }
)

# Branches that may be resumed into the main path by reassessment.
RESUMABLE_PHASES: frozenset[LifecyclePhase] = frozenset(
    {LifecyclePhase.NEEDS_MORE_EVIDENCE, LifecyclePhase.DECISION_READY, LifecyclePhase.APPROVED}
)

ALLOWED_TRANSITIONS: Mapping[LifecyclePhase, frozenset[LifecyclePhase]] = {
    LifecyclePhase.DETECTED: frozenset(
        {LifecyclePhase.CORROBORATED, LifecyclePhase.CLOSED_NO_EXPOSURE, LifecyclePhase.FAILED}
    ),
    LifecyclePhase.CORROBORATED: frozenset(
        {
            LifecyclePhase.EXPOSURE_SCOPED,
            LifecyclePhase.NEEDS_MORE_EVIDENCE,
            LifecyclePhase.CLOSED_NO_EXPOSURE,
            LifecyclePhase.FAILED,
        }
    ),
    LifecyclePhase.EXPOSURE_SCOPED: frozenset(
        {
            LifecyclePhase.STOCKOUT_SCORED,
            LifecyclePhase.NEEDS_MORE_EVIDENCE,
            LifecyclePhase.CLOSED_NO_EXPOSURE,
            LifecyclePhase.FAILED,
        }
    ),
    LifecyclePhase.STOCKOUT_SCORED: frozenset(
        {
            LifecyclePhase.INVESTIGATED,
            LifecyclePhase.NEEDS_MORE_EVIDENCE,
            LifecyclePhase.FAILED,
        }
    ),
    LifecyclePhase.INVESTIGATED: frozenset(
        {
            LifecyclePhase.DECISION_READY,
            LifecyclePhase.NEEDS_MORE_EVIDENCE,
            LifecyclePhase.CLOSED_NO_EXPOSURE,
            LifecyclePhase.FAILED,
        }
    ),
    LifecyclePhase.NEEDS_MORE_EVIDENCE: frozenset(
        {
            LifecyclePhase.CORROBORATED,
            LifecyclePhase.EXPOSURE_SCOPED,
            LifecyclePhase.STOCKOUT_SCORED,
            LifecyclePhase.INVESTIGATED,
            LifecyclePhase.CLOSED_NO_EXPOSURE,
            LifecyclePhase.FAILED,
        }
    ),
    LifecyclePhase.DECISION_READY: frozenset(
        {
            LifecyclePhase.APPROVED,
            LifecyclePhase.NEEDS_MORE_EVIDENCE,
            LifecyclePhase.FAILED,
        }
    ),
    LifecyclePhase.APPROVED: frozenset(
        {LifecyclePhase.DISPATCHED, LifecyclePhase.NEEDS_MORE_EVIDENCE, LifecyclePhase.FAILED}
    ),
    LifecyclePhase.DISPATCHED: frozenset({LifecyclePhase.VERIFIED, LifecyclePhase.FAILED}),
    LifecyclePhase.VERIFIED: frozenset(),
    LifecyclePhase.CLOSED_NO_EXPOSURE: frozenset(),
    LifecyclePhase.FAILED: frozenset(),
}


def can_transition(current: LifecyclePhase, target: LifecyclePhase) -> bool:
    """Return whether ``current -> target`` is an allowed canonical transition."""
    return target in ALLOWED_TRANSITIONS[current]


def transition(
    current: LifecyclePhase,
    target: LifecyclePhase,
    *,
    reason: str | None = None,
) -> LifecyclePhase:
    """Validate and return the target phase.

    Reasons are required for decision-ready and branch outcomes so persisted
    investigations always carry an explainable ending for that phase.
    """
    if not can_transition(current, target):
        raise LifecycleTransitionError(
            f"Cannot transition lifecycle from {current.value} to {target.value}."
        )
    if target in REASON_REQUIRED_PHASES and not (reason and reason.strip()):
        raise LifecycleTransitionError(f"Lifecycle phase {target.value} requires a reason.")
    return target


def reopen_for_reassessment(current: LifecyclePhase, *, reason: str) -> LifecyclePhase:
    """Reopen the same investigation at needs_more_evidence from any phase."""
    if not reason or not reason.strip():
        raise LifecycleTransitionError("Reassessment requires a reason.")
    if current is LifecyclePhase.NEEDS_MORE_EVIDENCE:
        return current
    return LifecyclePhase.NEEDS_MORE_EVIDENCE


def is_terminal(phase: LifecyclePhase) -> bool:
    """Return whether a phase has no outgoing transitions."""
    return phase in TERMINAL_PHASES


def is_resumable(phase: LifecyclePhase) -> bool:
    """Return whether reassessment may resume a phase into the main path."""
    return phase in RESUMABLE_PHASES
