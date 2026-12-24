# E2E Scenarios

Automated: `apps/web/tests/e2e/smoke.spec.ts` (sign-in shell renders;
all 12 routes return <400 and render the shell).

Live demo flow (executed for v0.2 screenshots against real API + PostgreSQL):
1. Register tenant owner → seed synthetic supply chain + intelligence context.
2. Create synthetic source → sync (3 events, normalized) → sync again (dedup).
3. Ingest/use Kaohsiung TWKHH event → exposure explain shows supplier lineage.
4. Investigate (conflict demo) → `decision_ready`, evidence + doc citations,
   4 recommendations, scenario comparisons.
5. Reassess → heartbeat/stage persisted, monitoring re-evaluated.
6. Run synthetic ML baseline → promote (owner) → create prediction
   (`synthetic_validation_only` visible in UI).
7. Monitoring evaluate → alerts + in-app notifications; ack/resolve.
8. Reports catalog → events JSON → CSV download (formula-neutralized, audited).
9. Settings → document ingest/search/delete; customer create; source sync.
10. Audit surface shows the full trail (source.synced, investigation.completed,
    ml.prediction_created, monitoring.evaluated, ...).

Screenshots: `docs/assets/screenshots/v02/{desktop,mobile}/` (24 captures,
1440×900 and 390×844, 0px mobile horizontal overflow measured on all routes).
