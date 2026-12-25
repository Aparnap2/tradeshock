# Proactive Monitoring

Domain: `packages/domain/src/tradeshock_domain/monitoring.py` (pure, deterministic).
Service: `apps/api/src/tradeshock_api/services_monitoring.py`.
Routes: `routes_monitoring.py`.

## Rule types
| Rule type | Triggers when |
|---|---|
| `exposure_threshold` | affected PO value (or supplier count via `params.metric`) ≥ threshold |
| `critical_supplier_region_event` | event country ∩ critical-supplier country ≠ ∅ |
| `shipment_delay` | delayed/customs-hold shipment count ≥ threshold |
| `inventory_below_safety` | lowest SKU coverage days < threshold |
| `new_event_for_investigation` | high/critical un-investigated event |

Defaults (50000 PO value, 1800s/3600s/900s cooldowns) are provisioned per tenant
on first use by `ensure_default_rules`.

## Dedup & cooldown (alert-storm bound)
Each trigger has a stable `dedup_key`. Suppression uses a unique
`(tenant_id, suppression_key)` where the key embeds a cooldown time bucket, so
at most one alert per rule+condition per window can persist; a recent-alert
lookup plus `rule.last_triggered_at` check short-circuit repeats. Integrity
violations on race are counted as suppressed, never errors. Naive datetimes
(SQLite) are normalized to UTC in the domain (`_as_utc`) — regression-tested.

## Lifecycle & notifications
Alerts: `open → acknowledged → resolved` (row-locked transitions, audited).
Each alert creates an in-app notification (`delivered`); if a rule params
`email_recipient` is set, an email notification is recorded as `skipped` with
an explicit "provider not configured" error — never silently dropped, never
faked as sent.

## Triggers
Evaluation runs after event ingest, connector sync (first 10 accepted events),
investigation reassessment, and via `POST /monitoring/evaluate` (the scheduled
endpoint; run it from cron/worker). Evaluation is tenant-scoped and bounded to
enabled rules.
