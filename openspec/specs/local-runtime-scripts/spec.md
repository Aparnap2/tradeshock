# local-runtime-scripts Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: Individual Container Lifecycle Scripts
Local development SHALL provide individual container lifecycle scripts (`scripts/start-db.sh`, `scripts/stop-db.sh`, `scripts/start-api.sh`, `scripts/stop-api.sh`, `scripts/start-worker.sh`, `scripts/stop-worker.sh`, `scripts/status.sh`, `scripts/reset-dev.sh`) instead of requiring Docker Compose as the default local workflow. The default local database container SHALL use the pinned `pgvector/pgvector:pg16` image (already cached locally when present; required for `pgvector`), while API, web, and worker run as host processes by default. Utility/mock containers SHALL prefer existing local Alpine/slim images (`alpine:3.20.3`, `python:3.12-slim`, `mockoon/cli:9.5.0`) before pulling new tags.

#### Scenario: Single container starts and stops cleanly
- **WHEN** a developer runs `./scripts/start-db.sh`, checks `./scripts/status.sh`, and then runs `./scripts/stop-db.sh`
- **THEN** only the pinned PostgreSQL 16 (`pgvector/pgvector:pg16`) container is started and stopped without starting API, worker, or deferred services

#### Scenario: Destructive reset requires explicit confirmation
- **WHEN** a developer runs `./scripts/reset-dev.sh` without `--yes` in an interactive session
- **THEN** the script asks for explicit confirmation before removing local development container state or volumes, and aborts safely if declined

### Requirement: Native and Remote Dependency Flexibility
The runtime and scripts SHALL allow infrastructure dependencies such as PostgreSQL to run natively on the host or remotely via `DATABASE_URL`, enabling development on machines that cannot run multiple Docker containers concurrently.

#### Scenario: API starts against an external database URL
- **WHEN** `DATABASE_URL` points to a native or remote PostgreSQL instance and `./scripts/start-db.sh` is not invoked
- **THEN** the API and Alembic migrations operate against that instance without requiring a local database container

### Requirement: Non-Root Container Definitions
Container images defined under `infrastructure/docker/` for API and worker services SHALL run as non-root users, use explicit base image tags, and exclude secrets from image layers.

#### Scenario: API container executes as non-root
- **WHEN** the API container is started via `./scripts/start-api.sh`
- **THEN** the container process runs with a non-root UID and starts without requiring Temporal, MLflow, Evidently, Grafana, or Kafka

