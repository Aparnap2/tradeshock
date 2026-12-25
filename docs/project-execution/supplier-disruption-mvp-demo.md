# Supplier Disruption MVP — Working Demo

The MVP demo is a reproducible, synthetic end-to-end walkthrough from event
detection through a verified mitigation decision. It uses the deterministic
synthetic demo dataset and never claims real-world accuracy.

## Demo flow

1. **Seed the synthetic supply chain**  
   `POST /api/v1/imports/seed-synthetic-demo`

2. **Ingest a synthetic port disruption**  
   `POST /api/v1/events/ingest` with the Kaohsiung port shutdown event.

3. **Investigate the event**  
   `POST /api/v1/investigations` with `include_conflict_demo=true`.

4. **Queue a mitigation recommendation**  
   From the Decisions & Approvals workspace, queue an approval request.

5. **Approve and execute a dry run**  
   Approve the action, then execute it with `dry_run=true`.

6. **Verify the mitigation**  
   The action reaches `verified` with a matching payload hash and receipt.

## Repro

The demo is executed by
[`scripts/capture-e2e-demo.mjs`](../../scripts/capture-e2e-demo.mjs),
which captures UI screenshots and a WebM video under `docs/assets/`.
