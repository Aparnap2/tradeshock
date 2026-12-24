"""Minimal Phase 0 worker skeleton (runs without Temporal or paid LLM keys)."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from uuid import uuid4

from tradeshock_agent_runtime.graph import (
    InvestigationSkeletonState,
    build_investigation_skeleton_graph,
)


def run_smoke_cycle() -> dict[str, object]:
    """Run one deterministic skeleton cycle to verify worker wiring."""
    graph = build_investigation_skeleton_graph()
    state = InvestigationSkeletonState(
        tenant_id=uuid4(),
        correlation_id=str(uuid4()),
        event_summary="Phase 0 worker startup self-check",
        requires_llm=False,
    )
    result = graph.invoke(
        state,
        config={"configurable": {"thread_id": f"smoke-{state.correlation_id}"}},
    )
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "service": "tradeshock-worker",
        "event": "worker_smoke_complete",
        "status": result["status"],
        "llm_calls": result["llm_calls"],
        "correlation_id": state.correlation_id,
    }


def main() -> None:
    """Emit structured JSON output for the worker skeleton self-check."""
    output = run_smoke_cycle()
    sys.stdout.write(json.dumps(output) + "\n")


if __name__ == "__main__":
    main()
