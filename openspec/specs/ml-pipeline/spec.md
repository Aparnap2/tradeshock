# ml-pipeline Specification

## Purpose
TBD - created by archiving change add-core-lifecycle. Update Purpose after archive.
## Requirements
### Requirement: Honest Synthetic-Labelled ML Evaluation and Promotion Gate
The ML pipeline SHALL enforce time-aware train/validation/test splits, establish simple statistical baselines before trained classifiers, report precision, recall, calibration, and false-alert rates by slice, label any synthetic-data evaluation strictly as `synthetic_validation_only`, and require explicit human approval before promoting any candidate model to active status.

#### Scenario: Candidate model cannot self-promote
- **WHEN** a candidate model completes training and evaluation
- **THEN** its registry status remains `candidate` and it is NOT promoted until an authorized human approves promotion

#### Scenario: Synthetic-only model carries explicit disclaimer
- **WHEN** a model is trained or evaluated exclusively on synthetic data
- **THEN** its status and prediction responses clearly carry `validation_scope="synthetic_validation_only"`

