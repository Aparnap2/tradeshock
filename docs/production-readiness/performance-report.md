# Performance & Scalability Report

## Measured Results (Real PostgreSQL 16, Single Local Host)
| Endpoint / Operation | Sample Size | p50 | p95 | p99 | Target (`prd.md`) |
| --- | --- | --- | --- | --- | --- |
| `GET /api/v1/health/ready` (`SELECT 1` over PG16 container) | `n = 40` | **`1.87 ms`** | **`2.28 ms`** | **`2.91 ms`** | `< 500 ms` p95 |

*(Measured via `tests/adversarial/test_postgres_stress_and_races.py::test_db_constraints_savepoint_and_latency_benchmark` against `pgvector/pgvector:pg16` on `127.0.0.1:5439`. No synthetic or fabricated figures.)*

## Optimizations Applied Based on Inspection
- **N+1 Query Elimination (`AUD-12`):** `GET /api/v1/investigations` previously executed `1 + N` SQL queries to load `EvidenceItemModel` rows. Replaced with a single batched `WHERE investigation_id IN (...)` query (`2` total queries regardless of page size).
- **Bounded Pagination (`AUD-15`):** Added `limit`/`offset` bounds on `GET /api/v1/events` (`le=500`) and `GET /api/v1/investigations` (`le=200`).
- **CSV Import Cap (`AUD-15`):** Enforced `_MAX_IMPORT_ROWS = 1000` per batch to prevent unbounded memory growth.

## Not Yet Benchmarked (Honest Disclosure)
- Multi-hundred-RPS load testing (`locust`/`k6`), large-dataset (`100k+` row) query plan (`EXPLAIN ANALYZE`) profiling, and `pgvector` HNSW/IVFFlat index recall/latency benchmarks have not been executed yet.
