# TradeShock Master Execution Checklist

Authoritative repository-backed delivery tracker synchronized with `openspec/` and [prd.md](../../prd.md).

- **Total Phases:** 13 (Phase 0 – Phase 12)
- **Total Items:** 162
- **Current Focus:** Phases 0–12 v0.1.0 MVP delivered, verified, and documented (OpenSpec: `12/12` specs strict valid; LLM mocked; ML `synthetic_validation_only`).
- **Status Legend:** `[ ]` Pending · `[~]` In Progress · `[x]` Verified Complete · `[!]` Blocked · `[-]` Deferred

> Note: Items beyond Phase 0 will each be converted into scoped OpenSpec change proposals, validated with `openspec validate <id> --strict`, implemented, verified, and archived before marking complete.

---

## Phase 0: Foundation and engineering infrastructure (11/11)
**OpenSpec Change:** `add-foundation-scaffold` (28/28 tasks verified)  
**Dependencies:** None  
**Exit Criteria:** A new developer can clone the repository, configure it, start PostgreSQL (`pgvector/pgvector:pg16`), run API and web on host, authenticate, run tests (including Mockoon HTTP mocks), and shut everything down without requiring deferred infrastructure.

- [x] P0-01 ADRs 0001–0007 and architecture/security documentation
- [x] P0-02 Monorepo, `uv` and `pnpm` workspaces
- [x] P0-03 Strict Python and TypeScript tooling (Ruff, `mypy --strict`, ESLint, Prettier)
- [x] P0-04 Shared domain types, contracts, and validated configuration
- [x] P0-05 PostgreSQL 16 (`pgvector/pgvector:pg16`), SQLAlchemy 2, and reversible Alembic migrations
- [x] P0-06 Tenant isolation, authentication (Argon2id + sessions), RBAC, and audit trail
- [x] P0-07 LangGraph skeleton and provider-agnostic LLM/embedding abstractions
- [x] P0-08 Structured logging, correlation IDs, OTel interface, and health endpoints
- [x] P0-09 Next.js shell, typed API client, and authentication UI
- [x] P0-10 Resource-conscious single-container lifecycle scripts (preferring existing Alpine/slim images)
- [x] P0-11 CI gates, Mockoon integration tests, coverage (≥80% core logic), and clean-start verification

## Phase 1: Supply-chain domain foundation (0/12)
**OpenSpec Change:** *TBD (`add-supply-chain-domain`)*  
**Dependencies:** Phase 0  
**Exit Criteria:** A tenant can import, validate, inspect, correct, and query a coherent supply-chain dataset. Every imported record has provenance and validation status. *(Reconcile exact fields against `prd.md` §4.1, §4.3, §11.)*

- [ ] P1-01 Define Supplier, SupplierSite, Product, SKU, and material models
- [ ] P1-02 Define purchase orders, inventory positions, and shipments
- [ ] P1-03 Define supplier-product and supplier-site relationships
- [ ] P1-04 Define lead times, delivery performance, and criticality
- [ ] P1-05 Define tenant ownership and data provenance
- [ ] P1-06 Define import formats and canonical domain contracts
- [ ] P1-07 Implement CSV/JSON import and validation
- [ ] P1-08 Implement deduplication and entity resolution
- [ ] P1-09 Implement data-quality scoring and error reporting
- [ ] P1-10 Implement versioning and change history
- [ ] P1-11 Build synthetic dataset generator with documented assumptions
- [ ] P1-12 Create realistic seed scenarios and repeatable fixtures

## Phase 2: External event intelligence (0/13)
**OpenSpec Change:** *TBD (`add-event-intelligence`)*  
**Dependencies:** Phase 1  
**Exit Criteria:** The system ingests external events reliably, retains original evidence, deduplicates observations, and never treats untrusted source text as executable instructions. *(Reconcile taxonomy with `prd.md` §4.2.)*

- [ ] P2-01 Define Event, EventSource, EventObservation, and EventEntity models
- [ ] P2-02 Define event taxonomy: geopolitical, weather, logistics, regulatory, financial, and operational
- [ ] P2-03 Implement source connector interface
- [ ] P2-04 Implement initial public/licensed source adapters
- [ ] P2-05 Implement scheduled polling and bounded ingestion
- [ ] P2-06 Normalize timestamps, locations, entities, and event categories
- [ ] P2-07 Deduplicate syndicated or repeated reports
- [ ] P2-08 Store original source references and retrieval timestamps
- [ ] P2-09 Extract claims and affected entities with structured outputs
- [ ] P2-10 Handle source failures, rate limits, malformed content, and retries
- [ ] P2-11 Record source reliability and freshness
- [ ] P2-12 Protect against prompt injection in external content
- [ ] P2-13 Implement event review and correction workflow

## Phase 3: Business context and exposure mapping (0/10)
**OpenSpec Change:** *TBD (`add-exposure-mapping`)*  
**Dependencies:** Phase 1, Phase 2  
**Exit Criteria:** Given an event, the system explains which business entities may be affected, why they are connected, and where dependency information is missing. *(Reconcile with `prd.md` §4.3.)*

- [ ] P3-01 Map events to countries, regions, ports, routes, and facilities
- [ ] P3-02 Map suppliers to their sites and geographic exposure
- [ ] P3-03 Map products and SKUs to suppliers and materials
- [ ] P3-04 Connect purchase orders, inventory, and shipments to dependencies
- [ ] P3-05 Calculate direct and indirect exposure where relationships are known
- [ ] P3-06 Represent missing or uncertain dependency relationships explicitly
- [ ] P3-07 Implement criticality and substitutability attributes
- [ ] P3-08 Build explainable exposure queries
- [ ] P3-09 Show affected suppliers, products, orders, and inventory
- [ ] P3-10 Track mapping confidence and data freshness

## Phase 4: Investigation and evidence engine (0/13)
**OpenSpec Change:** *TBD (`add-investigation-engine`)*  
**Dependencies:** Phase 2, Phase 3  
**Exit Criteria:** An investigation produces a reproducible, inspectable evidence package. Unsupported claims, fabricated citations, and unbounded agent loops fail validation. *(Reconcile state machine with `prd.md` §4.4.)*

- [ ] P4-01 Define investigation lifecycle and state transitions
- [ ] P4-02 Define investigation scope, objectives, and budgets
- [ ] P4-03 Implement deterministic pre-checks before LLM calls
- [ ] P4-04 Implement bounded LangGraph investigation flow
- [ ] P4-05 Implement evidence retrieval and source ranking
- [ ] P4-06 Store claims, evidence, citations, and supporting excerpts
- [ ] P4-07 Distinguish facts, inferences, assumptions, and unknowns
- [ ] P4-08 Resolve conflicting evidence without silently discarding disagreement
- [ ] P4-09 Implement confidence and evidence-quality assessment
- [ ] P4-10 Implement human review and investigation interruption
- [ ] P4-11 Persist graph state and resume interrupted investigations
- [ ] P4-12 Enforce time, token, tool-call, and retry budgets
- [ ] P4-13 Record complete investigation provenance

## Phase 5: Impact calculation and scenario analysis (0/12)
**OpenSpec Change:** *TBD (`add-impact-scenarios`)*  
**Dependencies:** Phase 3, Phase 4  
**Exit Criteria:** Deterministic, reproducible impact estimates with traceable inputs, explicit assumptions, and tests; the LLM does not perform authoritative arithmetic. *(Reconcile formulas with `prd.md` §4.5, §4.7.)*

- [ ] P5-01 Define deterministic impact calculation contracts
- [ ] P5-02 Calculate affected purchase orders and quantities
- [ ] P5-03 Calculate inventory coverage and days of supply
- [ ] P5-04 Estimate delayed supply and potential stockout windows
- [ ] P5-05 Calculate revenue, margin, and working-capital exposure where inputs exist
- [ ] P5-06 Model alternative lead times and disruption durations
- [ ] P5-07 Model substitution and alternative sourcing assumptions
- [ ] P5-08 Calculate expedited freight and mitigation cost estimates
- [ ] P5-09 Support best/base/worst-case scenarios
- [ ] P5-10 Represent uncertainty ranges and sensitivity to assumptions
- [ ] P5-11 Version calculation inputs, formulas, and outputs
- [ ] P5-12 Test calculations against manually verified fixtures

## Phase 6: Recommendations and decision support (0/10)
**OpenSpec Change:** *TBD (`add-recommendations`)*  
**Dependencies:** Phase 4, Phase 5  
**Exit Criteria:** Every recommendation explains why it exists, what evidence supports it, what assumptions it depends on, and what trade-offs it introduces.

- [ ] P6-01 Define Recommendation and MitigationOption models
- [ ] P6-02 Generate mitigation alternatives from approved capabilities
- [ ] P6-03 Compare cost, time, risk, and operational trade-offs
- [ ] P6-04 Rank options using transparent configurable criteria
- [ ] P6-05 Show evidence and calculation lineage for each recommendation
- [ ] P6-06 Identify missing information and conditions for action
- [ ] P6-07 Support user-defined constraints and risk tolerance
- [ ] P6-08 Present alternatives rather than silently selecting one
- [ ] P6-09 Record recommendation versions and rationale
- [ ] P6-10 Capture user decisions and rejection reasons

## Phase 7: Human approval and controlled execution (0/12)
**OpenSpec Change:** *TBD (`add-approval-execution`)*  
**Dependencies:** Phase 6  
**Exit Criteria:** No consequential external action executes without required approval. Duplicate requests do not create duplicate effects. Failed actions are visible and recoverable. *(Reconcile with `prd.md` §4.8, §4.9, §6.)*

- [ ] P7-01 Define approval policies and role permissions
- [ ] P7-02 Define action catalog and action schemas
- [ ] P7-03 Require explicit approval for consequential actions
- [ ] P7-04 Implement approval expiry and revocation
- [ ] P7-05 Implement idempotent action dispatch
- [ ] P7-06 Implement bounded retries and dead-letter handling
- [ ] P7-07 Implement execution state tracking
- [ ] P7-08 Implement dry-run mode and sandbox execution
- [ ] P7-09 Implement action audit trail and actor attribution
- [ ] P7-10 Verify execution results independently
- [ ] P7-11 Support rollback or compensating actions where possible
- [ ] P7-12 Prevent unauthorized purchasing, payments, or supplier switching

## Phase 8: ML and predictive intelligence (0/14)
**OpenSpec Change:** *TBD (`add-ml-pipeline`)*  
**Dependencies:** Phase 1, Phase 2  
**Exit Criteria:** No model is presented as predictive or production-ready without appropriate real-data evaluation. Synthetic-data results are labelled as synthetic validation only. *(Reconcile with `prd.md` §4.6, §18.1.)*

- [ ] P8-01 Define ML use cases and measurable prediction targets
- [ ] P8-02 Create dataset versioning and lineage
- [ ] P8-03 Separate synthetic data from real historical observations
- [ ] P8-04 Build feature engineering pipelines
- [ ] P8-05 Create time-aware train/validation/test splits
- [ ] P8-06 Establish simple statistical and rule-based baselines
- [ ] P8-07 Train candidate models only where data supports them
- [ ] P8-08 Evaluate calibration, precision, recall, and false-alert rates
- [ ] P8-09 Evaluate performance by supplier, event type, and time period
- [ ] P8-10 Track drift and missing-data effects
- [ ] P8-11 Document leakage risks and dataset limitations
- [ ] P8-12 Create model registry/version interface when justified
- [ ] P8-13 Expose prediction confidence and limitations
- [ ] P8-14 Require approval before promoting models to decision-critical use

## Phase 9: User experience and operational workspace (0/13)
**OpenSpec Change:** *TBD (`add-operational-workspace`)*  
**Dependencies:** Phases 1–7  
**Exit Criteria:** A user can complete the core lifecycle through the interface and understand state, evidence, uncertainty, and next required action at every step. *(Reconcile with `prd.md` §5.)*

- [ ] P9-01 Implement tenant and organization workspace
- [ ] P9-02 Build supplier and supply-chain overview
- [ ] P9-03 Build event monitoring and event detail views
- [ ] P9-04 Build exposure and affected-entity views
- [ ] P9-05 Build investigation workspace and evidence viewer
- [ ] P9-06 Build impact and scenario comparison views
- [ ] P9-07 Build recommendation and approval interface
- [ ] P9-08 Build execution and verification timeline
- [ ] P9-09 Build data import, validation, and error views
- [ ] P9-10 Build source configuration and monitoring views
- [ ] P9-11 Build audit and usage/cost views
- [ ] P9-12 Add accessible loading, empty, error, and degraded states
- [ ] P9-13 Ensure no fabricated demo metrics appear as live data

## Phase 10: Reliability, security and resilience (0/15)
**OpenSpec Change:** *TBD (`add-hardening-security`)*  
**Dependencies:** Phases 1–9  
**Exit Criteria:** Failure injection, security tests, and recovery exercises demonstrate the system fails safely, isolates tenants, and preserves recoverable state. *(Reconcile with `prd.md` §7.2, §8, §15.)*

- [ ] P10-01 Threat model APIs, workers, agents, connectors, and sandbox
- [ ] P10-02 Enforce tenant isolation in application and database layers
- [ ] P10-03 Test authorization bypass and cross-tenant access
- [ ] P10-04 Protect secrets and sensitive data
- [ ] P10-05 Validate inputs and external content
- [ ] P10-06 Enforce SSRF and outbound network restrictions
- [ ] P10-07 Apply timeouts, bounded retries, backoff, and circuit breaking
- [ ] P10-08 Implement queue/outbox/inbox patterns where required
- [ ] P10-09 Enforce idempotency across event ingestion and execution
- [ ] P10-10 Handle partial failure and dependency outages
- [ ] P10-11 Implement backup and restore procedures
- [ ] P10-12 Test migrations, rollback, and disaster recovery
- [ ] P10-13 Implement retention, deletion, and export policies
- [ ] P10-14 Run dependency and container security checks
- [ ] P10-15 Add resource limits and worker concurrency controls

## Phase 11: Deployment and production operations (0/14)
**OpenSpec Change:** *TBD (`add-deployment-ops`)*  
**Dependencies:** Phase 10  
**Exit Criteria:** A clean deployment can be operated, monitored, backed up, restored, and rolled back by following documented procedures.

- [ ] P11-01 Choose and document deployment topology
- [ ] P11-02 Configure production database and migrations
- [ ] P11-03 Configure secrets, environment, and identity provider
- [ ] P11-04 Set up TLS, domain, and ingress
- [ ] P11-05 Configure worker lifecycle and durable processing
- [ ] P11-06 Configure persistent storage and backups
- [ ] P11-07 Configure observability export and alerting
- [ ] P11-08 Add health, readiness, and dependency checks
- [ ] P11-09 Define SLOs and operational thresholds
- [ ] P11-10 Create deployment and rollback runbooks
- [ ] P11-11 Create incident response and recovery runbooks
- [ ] P11-12 Measure latency, throughput, cost, and failure rates
- [ ] P11-13 Verify production startup from clean deployment
- [ ] P11-14 Perform load and recovery tests

## Phase 12: Release, validation and handover (0/13)
**OpenSpec Change:** *TBD (`add-release-handover`)*  
**Dependencies:** Phase 11  
**Exit Criteria:** Every committed requirement is implemented or explicitly deferred with justification. Final report links to actual test evidence, artifacts, and known limitations.

- [ ] P12-01 Run complete unit, integration, contract, security, and E2E suites
- [ ] P12-02 Validate every OpenSpec requirement and scenario
- [ ] P12-03 Verify all migrations from empty and upgrade paths
- [ ] P12-04 Verify all external integrations in controlled test environments
- [ ] P12-05 Run end-to-end event-to-verification scenarios
- [ ] P12-06 Document known limitations and unsupported cases
- [ ] P12-07 Complete architecture and API documentation
- [ ] P12-08 Complete operator and user documentation
- [ ] P12-09 Produce reproducible demo dataset and walkthrough
- [ ] P12-10 Prepare release notes and versioning
- [ ] P12-11 Perform final repository and secret scan
- [ ] P12-12 Verify no uncommitted changes or failing CI checks
- [ ] P12-13 Create final completion report with evidence and remaining risks
