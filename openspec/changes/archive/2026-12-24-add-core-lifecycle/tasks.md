## 1. Domain Engines (Deterministic, Zero LLM Arithmetic)
- [x] 1.1 Implement exposure mapping engine (`exposure.py`) with direct/indirect links and explicit missingness
- [x] 1.2 Implement deterministic Decimal impact & scenario calculator (`impact.py`, version `impact_v1.0.0`)
- [x] 1.3 Implement explainable recommendation & mitigation ranker (`recommendations.py`)
- [x] 1.4 Implement external policy engine, action catalog, payload-hash binding, and forbidden-action blocks (`policies.py`)

## 2. Database, LangGraph & API
- [x] 2.1 Add SQLAlchemy models & reversible migration `0003_lifecycle_schemas.py` (`sources`, `events`, `context`, `investigations`, `evidence`, `analytics`, `scenarios`, `recommendations`, `policies`, `actions`, `ml`)
- [x] 2.2 Implement bounded LangGraph investigation graph with deterministic pre-check, mock-LLM synthesis, citation check, conflict preservation, and human-approval interrupt/resume
- [x] 2.3 Expose full `/api/v1/*` lifecycle routes with RBAC, tenant isolation, idempotency, dry-run execution, independent verification, and audit logging

## 3. Verification
- [x] 3.1 Verify manually calculated impact fixtures, conflict preservation, rejected fabricated citations, approval payload tampering, duplicate action prevention, and end-to-end event-to-verification test
