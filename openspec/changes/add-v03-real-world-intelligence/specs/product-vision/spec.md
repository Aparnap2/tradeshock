## ADDED Requirements
### Requirement: Product Vision — Supply Chain Disruption Intelligence & Response
The system SHALL be positioned as a practical supply-chain disruption intelligence and response product, not a generic supply-chain dashboard, an autonomous agent framework, or an enterprise architecture experiment.

#### Scenario: Six product capabilities are defined
- **WHEN** the product definition is read
- **THEN** the six capabilities are listed: Monitor, Understand exposure, Investigate, Predict, Recommend and respond, Learn and improve

#### Scenario: Architecture keep/drop decisions are explicit
- **WHEN** an architecture decision is evaluated
- **THEN** the decision is classified as keep or drop, with rationale: PostgreSQL + pgvector, LangGraph, a scikit-learn ML pipeline, a scoped Docker sandbox, RAG with real embeddings/citations/provenance, a PostgreSQL-backed event scheduler, and outbox/retries are kept; Kubernetes, microservices, Redis/Kafka, and dedicated MLflow infrastructure are dropped for this stage

### Requirement: Scoped ML Pipeline and Docker Sandbox
The system SHALL define the ML pipeline scope (disruption classification, supplier risk prediction, lead-time prediction) and the Docker sandbox scope (CSV/XLSX/document parsing, untrusted external file processing, feature extraction, ML training/evaluation, reproducible scenario sims) with enforced limits (CPU/memory, timeouts, no privileged containers, read-only root where possible, restricted network, explicit I/O mounts, cleanup after execution).

#### Scenario: ML pipeline scope is fixed
- **WHEN** the ML pipeline design is read
- **THEN** the three prediction problems are listed with business use

#### Scenario: Sandbox boundaries are enforced
- **WHEN** a sandbox job is defined
- **THEN** resource limits, timeout, no privileged container, restricted network, explicit input/output mounts, and post-run cleanup are specified

### Requirement: Feature Gating Score
A feature SHALL be gated by the score \( S = 0.35B + 0.25R + 0.20U + 0.20E \) with each factor scored 0–10; a feature generally requires \( S \geq 7 \) unless it is security-critical.

#### Scenario: Feature scoring is applied
- **WHEN** a candidate feature is proposed
- **THEN** its business value, reliability improvement, user usefulness, and engineering leverage are scored 0–10 and combined into \( S \); security-critical work is exempt from the threshold
