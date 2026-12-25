"""Scenario suite invariants: 20-30 cases and all frozen adversarial kinds."""

from __future__ import annotations

from tradeshock_domain.scenario_suite import (
    ADVERSARIAL_EXPECTED_OUTCOMES,
    SCENARIO_CASES,
)


def test_scenario_suite_has_between_20_and_30_cases() -> None:
    assert 20 <= len(SCENARIO_CASES) <= 30


def test_scenario_suite_contains_every_frozen_adversarial_kind() -> None:
    adversarial_ids = {
        case.scenario_id for case in SCENARIO_CASES if case.category == "adversarial"
    }
    assert adversarial_ids == set(ADVERSARIAL_EXPECTED_OUTCOMES)


def test_scenario_cases_have_descriptions_and_expected_outcomes() -> None:
    for case in SCENARIO_CASES:
        assert case.description
        assert case.expected_outcome


def test_scenario_suite_expected_outcomes_are_consistent_with_category() -> None:
    for case in SCENARIO_CASES:
        if case.category == "business":
            assert case.expected_outcome in {"verified", "needs_review"}
        else:
            assert case.expected_outcome == case.scenario_id
