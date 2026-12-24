# observability-foundation Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: Structured Logging with Correlation IDs
Backend API and worker processes SHALL emit structured JSON logs containing timestamp, severity level, service name, event name, and `correlation_id` (plus `tenant_id` when authenticated), propagating `X-Correlation-ID` on every HTTP request and response.

#### Scenario: Request generates or propagates a correlation ID
- **WHEN** a client sends an HTTP request with or without an `X-Correlation-ID` header
- **THEN** the response echoes a valid `X-Correlation-ID` header and structured log entries emitted during handling include that exact ID

#### Scenario: Sensitive values are excluded from logs
- **WHEN** authentication or configuration errors are logged
- **THEN** passwords, session tokens, API keys, and database credentials are not emitted in log output

### Requirement: OpenTelemetry Instrumentation Interface
The application SHALL initialize OpenTelemetry tracing/metrics interfaces with a lightweight default (no-op or console exporter) and optional OTLP export configured via environment variables so Grafana/collectors are not required for startup.

#### Scenario: Application starts without an OpenTelemetry collector
- **WHEN** no OTLP endpoint is configured
- **THEN** the API and worker start normally and instrumentation calls execute safely without connection errors

### Requirement: Liveness and Readiness Endpoints
The API SHALL expose `/api/v1/health/live` and `/api/v1/health/ready` under the versioned API prefix.

#### Scenario: Readiness reflects database availability with bounded timeout
- **WHEN** PostgreSQL is reachable
- **THEN** `/api/v1/health/ready` returns HTTP `200` with component status
- **AND** when PostgreSQL is unreachable within the configured timeout, `/api/v1/health/ready` returns HTTP `503` without hanging or leaking connection secrets

