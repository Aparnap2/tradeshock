"""Qualification metric summary tests."""

from __future__ import annotations

from decimal import Decimal

from tradeshock_domain.qualification_metrics import (
    SandboxRunRecord,
    compute_qualification_metrics,
)
from tradeshock_domain.scenario_suite import SCENARIO_CASES


def test_compute_qualification_metrics_uses_frozen_suite_and_sandbox_records() -> None:
    runs = (
        SandboxRunRecord(delay_days=14, total_unmet_units=Decimal("70.00")),
        SandboxRunRecord(delay_days=30, total_unmet_units=None),
    )
    metrics = compute_qualification_metrics(
        SCENARIO_CASES,
        runs,
        calibration=0.85,
        reproducibility=True,
        recovery=True,
    )
    # 12 business cases, 5 of which are "verified".
    assert metrics.investigation_completion_rate == 5 / 12
    assert metrics.citation_validity == 5 / 12
    assert metrics.detection_latency == 30
    assert metrics.exposure_correctness == 1
    assert metrics.false_positives == 12
    assert metrics.calibration == 0.85
    assert metrics.reproducibility is True
    assert metrics.recovery is True
    assert metrics.cost_per_investigation is None
