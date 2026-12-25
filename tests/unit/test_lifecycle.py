"""Canonical disruption investigation lifecycle transition tests."""

from __future__ import annotations

from itertools import pairwise

import pytest

from tradeshock_domain.lifecycle import (
    ALLOWED_TRANSITIONS,
    HAPPY_PATH,
    TERMINAL_PHASES,
    LifecyclePhase,
    LifecycleTransitionError,
    can_transition,
    is_resumable,
    is_terminal,
    reopen_for_reassessment,
    transition,
)


def test_happy_path_is_strictly_sequential() -> None:
    for current, target in pairwise(HAPPY_PATH):
        assert can_transition(current, target)
        reason = "evidence complete" if target is LifecyclePhase.DECISION_READY else None
        assert transition(current, target, reason=reason) is target
    for index, current in enumerate(HAPPY_PATH):
        for later in HAPPY_PATH[index + 2 :]:
            assert not can_transition(current, later), (current, later)


def test_branch_phases_require_explainable_reasons() -> None:
    for target in (
        LifecyclePhase.DECISION_READY,
        LifecyclePhase.NEEDS_MORE_EVIDENCE,
        LifecyclePhase.CLOSED_NO_EXPOSURE,
        LifecyclePhase.FAILED,
    ):
        source = {
            LifecyclePhase.DECISION_READY: LifecyclePhase.INVESTIGATED,
            LifecyclePhase.NEEDS_MORE_EVIDENCE: LifecyclePhase.CORROBORATED,
            LifecyclePhase.CLOSED_NO_EXPOSURE: LifecyclePhase.DETECTED,
            LifecyclePhase.FAILED: LifecyclePhase.DETECTED,
        }[target]
        with pytest.raises(LifecycleTransitionError):
            transition(source, target)
        with pytest.raises(LifecycleTransitionError):
            transition(source, target, reason="   ")
        assert transition(source, target, reason="explainable cause") is target


def test_needs_more_evidence_resumes_into_main_path_without_skipping_forward_gates() -> None:
    branch = LifecyclePhase.NEEDS_MORE_EVIDENCE
    assert can_transition(LifecyclePhase.CORROBORATED, branch)
    for target in (
        LifecyclePhase.CORROBORATED,
        LifecyclePhase.EXPOSURE_SCOPED,
        LifecyclePhase.STOCKOUT_SCORED,
        LifecyclePhase.INVESTIGATED,
    ):
        assert can_transition(branch, target)
    assert not can_transition(branch, LifecyclePhase.DECISION_READY)
    assert not can_transition(branch, LifecyclePhase.APPROVED)
    # Resuming forward does not require a fresh reason; branches still do.
    assert transition(branch, LifecyclePhase.STOCKOUT_SCORED) is LifecyclePhase.STOCKOUT_SCORED


def test_approval_dispatch_verification_cannot_be_skipped_or_reversed() -> None:
    with pytest.raises(LifecycleTransitionError):
        transition(LifecyclePhase.DECISION_READY, LifecyclePhase.DISPATCHED)
    with pytest.raises(LifecycleTransitionError):
        transition(LifecyclePhase.DECISION_READY, LifecyclePhase.VERIFIED)
    with pytest.raises(LifecycleTransitionError):
        transition(LifecyclePhase.APPROVED, LifecyclePhase.DECISION_READY)
    with pytest.raises(LifecycleTransitionError):
        transition(LifecyclePhase.VERIFIED, LifecyclePhase.DETECTED)


@pytest.mark.parametrize(
    "terminal",
    [
        LifecyclePhase.VERIFIED,
        LifecyclePhase.CLOSED_NO_EXPOSURE,
        LifecyclePhase.FAILED,
    ],
)
def test_terminal_phases_have_no_outgoing_transitions(terminal: LifecyclePhase) -> None:
    assert is_terminal(terminal)
    assert ALLOWED_TRANSITIONS[terminal] == frozenset()
    assert not is_resumable(terminal)


def test_lifecycle_graph_invariants() -> None:
    for phase, targets in ALLOWED_TRANSITIONS.items():
        assert all(isinstance(phase, LifecyclePhase) for phase in [phase])
        for target in targets:
            assert isinstance(target, LifecyclePhase)
            assert target is not phase
        if phase in TERMINAL_PHASES:
            assert not targets
        else:
            assert targets, f"non-terminal phase {phase} is unreachable"
    assert is_resumable(LifecyclePhase.NEEDS_MORE_EVIDENCE)
    assert is_resumable(LifecyclePhase.DECISION_READY)
    assert is_resumable(LifecyclePhase.APPROVED)
    assert not is_resumable(LifecyclePhase.DETECTED)


def test_reassessment_reopens_any_phase_at_needs_more_evidence_with_reason() -> None:
    for phase in LifecyclePhase:
        assert reopen_for_reassessment(phase, reason="new evidence") is (
            LifecyclePhase.NEEDS_MORE_EVIDENCE
        )
    with pytest.raises(LifecycleTransitionError):
        reopen_for_reassessment(LifecyclePhase.VERIFIED, reason="   ")
