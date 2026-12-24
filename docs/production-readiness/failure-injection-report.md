# Failure Injection Report

| Failure Mode | Tested? | Actual Observed Outcome |
| --- | --- | --- |
| LLM transient HTTP 503 under retry limit (`max_retries=2`) | Yes (unit + Mockoon CLI) | Retried exactly 3 total attempts, then raised typed `ExternalProviderError` |
| LLM malformed JSON / invalid Pydantic schema | Yes (unit + Mockoon CLI) | Rejected safely with `ExternalProviderError`; zero unvalidated output accepted |
| Token budget exhaustion before dispatch | Yes (`test_llm_provider_rejects_budget_exceeded_before_dispatch`) | Refused external HTTP dispatch, raised `BudgetExceededError`, emitted `budget_exceeded` usage record |
| Fabricated citation ID in investigation claim | Yes (`test_investigation_graph_and_citation_verification`) | Rejected claim with `fabricated_citation:ev-fake` |
| Prompt injection inside external event body | Yes (unit + E2E) | Flagged `prompt_injection_suspected=true`, redacted & fenced, zero autonomous action triggered |
| Approval payload tampering after approval | Yes (unit + E2E) | Rejected execution with HTTP `409` hash mismatch |
| Approval expiry | Yes (`test_recommendations_and_policy_guards`) | Rejected execution with `AuthorizationError` |
| Unhandled server exception | Code inspected + handler added (`AUD-11`) | Catch-all handler returns structured `ErrorResponse` JSON with `correlation_id` (no traceback leaked) |
| Database container wipe & restore | Yes (`backup-db.sh` → `reset-dev.sh --yes` → `restore-db.sh`) | Clean restore into fresh PostgreSQL 16 volume |
| API / DB process crash mid-LangGraph run | **Documented limitation (`AUD-17`)** | Phase 4 uses `InMemorySaver`; checkpoints do not survive API process restart until Postgres checkpointer is wired |
| Disk exhaustion simulation | **Not executed** | Deferred to isolated staging environment to avoid harming host filesystem |
