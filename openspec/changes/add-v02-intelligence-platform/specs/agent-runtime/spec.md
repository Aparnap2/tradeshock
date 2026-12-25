## ADDED Requirements
### Requirement: Staged Bounded Investigation with Durable Resume
The system SHALL execute investigations through bounded stages (precheck, evidence review, contradiction check, impact scoping, synthesis, uncertainty review), persist stage/heartbeat/engine mode/failure reason on the investigation record, checkpoint graph state durably in PostgreSQL, and support reassessment that resumes from the prior checkpoint with refreshed exposure and evidence.

#### Scenario: Reassessment resumes from checkpoint
- **WHEN** an analyst reassesses a completed investigation on PostgreSQL
- **THEN** the response reports `resumed_from_checkpoint=true`, stage `completed`, and a fresh heartbeat

### Requirement: Opt-in Live LLM with Citation Verification
Live LLM synthesis SHALL be disabled by default (`AGENT_LIVE_LLM_ENABLED=false`, deterministic `MOCK_LLM`). When enabled, every live claim MUST cite persisted evidence IDs; unverifiable or fabricated citations fall back to the deterministic summary with engine mode `LIVE_LLM_FALLBACK_MOCK` and a recorded failure reason.

#### Scenario: Fabricated citation is rejected
- **WHEN** a live provider returns a claim citing an unknown evidence ID
- **THEN** the claim is rejected, the deterministic summary is used, and no unsupported statement reaches the investigation summary
