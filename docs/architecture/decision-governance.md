# Decision Governance

Unchanged v0.1 core, now fed by richer investigations:

1. **Recommendations** — deterministic ranked mitigations with cost, lead time,
   trade-offs, preconditions, approval requirement, and lineage
   (`scenario_id`, `formula_version`). Generated only when exposure exists.
2. **Actions** — created with idempotency key + payload hash; payload-bound.
3. **Approval** — approver role required; approval binds payload hash and
   expiry (`verify_approval_binding`); tampered payloads are rejected (409).
4. **Execution** — dry-run sandbox or controlled mock dispatch only;
   `execute_payment` and autonomous consequential writes remain hard-blocked by policy.
5. **Verification** — independent hash recomputation; `verified`/`failed`
   recorded with evidence. Duplicate executions replay idempotently.

## Reports governance
`GET /reports/{key}` is tenant-scoped and read-only. CSV export requires
analyst+, neutralizes formula-leading cells (`= + - @ tab CR` → apostrophe
prefix), and writes a `report.exported` audit event with row count.
