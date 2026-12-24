## Why
An external event is meaningless until TradeShock maps it to the tenant's actual suppliers, sites, products, SKUs, purchase orders, inventory positions, and shipments—explicitly distinguishing facts from missing/uncertain relationships.

## What Changes
- Add pure deterministic exposure-mapping logic in `packages/domain/src/tradeshock_domain/exposure.py`.
- Add pure deterministic impact & scenario calculation engine in `packages/domain/src/tradeshock_domain/impact.py` (Decimal arithmetic, versioned formulas, explicit missingness).
- Add pure recommendation & mitigation ranking engine in `packages/domain/src/tradeshock_domain/recommendations.py`.
- Add pure external policy engine & payload-hash binding in `packages/domain/src/tradeshock_domain/policies.py`.
- Add LangGraph bounded investigation workflow (`packages/agent-runtime/src/tradeshock_agent_runtime/investigation_graph.py`) with deterministic pre-checks, evidence citations, conflict preservation, budgets, mock-LLM synthesis, and human-approval interrupt/resume.
- Persist `context`, `investigations`, `evidence`, `analytics`, `scenarios`, `recommendations`, `policies`, `actions`, and `ml` schemas in migration `0003_lifecycle_schemas.py`.
- Expose complete `/api/v1/{exposure,investigations,evidence,scenarios,recommendations,approvals,actions,models,predictions,audit,usage}/*` endpoints.

## Impact
- Affected specs: new capabilities `lifecycle-intelligence`, `controlled-execution`, `ml-pipeline`, `operational-workspace`
- Affected code: `packages/domain`, `packages/contracts`, `packages/database`, `packages/agent-runtime`, `apps/api`, `ml/`, `tests/`
