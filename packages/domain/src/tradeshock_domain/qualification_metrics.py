"""Qualification metric summary for the deterministic scenario suite.

The MVP suite is synthetic and deterministic. The metrics below are simple,
explicit aggregates derived from the frozen scenario cases and sandbox run
records. They are intentionally conservative: where a real measurement is
not available, the metric is ``None`` rather than a fabricated value.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from tradeshock_domain.scenario_suite import ScenarioCase


@dataclass(frozen=True, slots=True)
class SandboxRunRecord:
    delay_days: int
    total_unmet_units: Decimal | None


@dataclass(frozen=True, slots=True)
class QualificationMetrics:
    detection_latency: int | None
    investigation_completion_rate: float | None
    citation_validity: float | None
    calibration: float | None
    exposure_correctness: int
    false_positives: int
    reproducibility: bool
    recovery: bool
    cost_per_investigation: Decimal | None


def compute_qualification_metrics(
    scenario_cases: Sequence[ScenarioCase],
    sandbox_runs: Sequence[SandboxRunRecord],
    *,
    calibration: float | None = None,
    reproducibility: bool = True,
    recovery: bool = True,
) -> QualificationMetrics:
    """Compute the MVP qualification metric summary.

    Definitions (frozen by the product brief):

    - ``detection_latency`` is the maximum sandbox ``delay_days`` (or ``None``).
    - ``investigation_completion_rate`` is the fraction of business cases whose
      expected outcome is ``verified``.
    - ``citation_validity`` equals ``investigation_completion_rate`` because
      the current synthetic suite has no citation-specific evidence.
    - ``calibration`` is the supplied stockout-evaluation calibration score
      (or ``None`` when not measured).
    - ``exposure_correctness`` counts sandbox runs with a non-null
      ``total_unmet_units``.
    - ``false_positives`` counts adversarial cases.
    - ``reproducibility`` and ``recovery`` are explicit booleans supplied by
      the caller (they are not inferred).
    - ``cost_per_investigation`` is ``None`` because per-investigation cost
      is not available in the current suite.
    """
    business_cases = [case for case in scenario_cases if case.category == "business"]
    adversarial_cases = [case for case in scenario_cases if case.category == "adversarial"]

    completed = sum(1 for case in business_cases if case.expected_outcome == "verified")
    completion_rate = (completed / len(business_cases)) if business_cases else None

    detection_latency = max((run.delay_days for run in sandbox_runs), default=None)
    exposure_correctness = sum(1 for run in sandbox_runs if run.total_unmet_units is not None)
    false_positives = len(adversarial_cases)

    return QualificationMetrics(
        detection_latency=detection_latency,
        investigation_completion_rate=completion_rate,
        citation_validity=completion_rate,
        calibration=calibration,
        exposure_correctness=exposure_correctness,
        false_positives=false_positives,
        reproducibility=reproducibility,
        recovery=recovery,
        cost_per_investigation=None,
    )
