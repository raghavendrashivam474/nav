# Changelog

All notable changes to NAV (*Navigate · Augment · Venture*) are documented in this file.
The project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased] - S32 Engineering Hardening & Baseline Stabilization
### Fixed
- capabilities/decision/engine.py: Added explicit None checks for self._gateway and model gateway responses in _decide_semantic to prevent AttributeError: 'NoneType' object has no attribute 'content'.
- capabilities/decision/engine.py: Added dictionary schema validation in _clean_and_parse_json to guard against non-dictionary JSON payloads (lists, primitives).
- core/contracts/action.py: Promoted _STATE_OUTCOME_MAP to a module-level constant to comply with Ruff RUF067; removed unused datetime.timezone import.
- capabilities/action/engine.py: Replaced deprecated 	yping.Callable with collections.abc.Callable (UP035); removed unused is_valid_transition import.
- capabilities/action/service.py: Sorted and grouped imports cleanly (I001).
- core/contracts/__init__.py: Cleaned action contract re-exports and sorted imports (I001).
- 	ests/test_s29_action.py: Replaced unused variable assignments with explicit exception matching pytest.raises(ValueError, match="ActionRequest.target must not be empty") (F841).
- 	ests/: Resolved all 27 Mypy typing errors across adversarial and capability test suites without weakening test coverage or using type ignores.

### Added
- 	ests/test_s28_decision.py: Added 	est_model_gateway_returns_none_or_empty_falls_back and 	est_model_json_returning_non_dict_structure_falls_back.
- docs/s32/cognitive-integration-contract-proposal.md: Formal specification for S28 $\rightarrow$ S29 $\rightarrow$ S30 cognitive integration loop.
- docs/s32/: S32 baseline, implementation, quality gate, architectural decisions, known limitations, and final engineering reports.

### Changed
- LICENSE: Upgraded license file to full official Apache License 2.0 text.
- README.md: Reconciled architecture overview, setup guides, and sprint status tables to v2.8 / S32.
- docs/architecture.md: Completely rewritten to accurately describe implemented v2.8 architecture and invariants.
- docs/roadmap.md: Updated roadmap from frozen S6 baseline to v2.8 actual delivery trajectory.

---

## [2.8.0] - 2026-12-09 - Sprint S31 (Project Introspection & Architectural Reconnaissance)
### Added
- Complete repository baseline and architectural reconnaissance reports (docs/s31/).
- Comprehensive technical debt register documenting 30 identified debt items across 7 categories.
- Cognitive capability assessment across S23–S30 capability contracts and engines.
- Future architecture and persistence assessments.

---

## [2.7.0] - 2026-09-08 - Sprint S30 (Observation Capability)
### Added
- core/contracts/observation.py: ObservationRequest, ObservationResponse, ObservationTarget, and ObservationEngineProtocol.
- capabilities/observation/engine.py: ObservationEngine verifying execution state against expected criteria.
- capabilities/observation/service.py: ObservationService capability facade with registered capability protocol.
- 	ests/test_s30_observation.py and 	ests/test_s30_adversarial.py: Full test coverage for observation scenarios.
- docs/architecture/decisions/0020-s30-observation-capability.md: ADR-0020.

---

## [2.6.0] - 2026-09-08 - Sprint S29 (Action Capability)
### Added
- core/contracts/action.py: ActionRequest, ActionResponse, ActionState, and ActionEngineProtocol.
- capabilities/action/engine.py: Policy-governed, sandboxed ActionEngine.
- capabilities/action/service.py: ActionService with strict state validation and error isolation.
- 	ests/test_s29_action.py and 	ests/test_s29_adversarial.py: Comprehensive action test suite.
- docs/architecture/decisions/0019-s29-action-capability.md: ADR-0019.

---

## [2.5.0] - 2026-09-08 - Sprint S28 (Decision Capability)
### Added
- core/contracts/decision.py: DecisionRequest, DecisionResponse, DecisionOutcome, DecisionCriteria.
- capabilities/decision/engine.py: Multi-criteria DecisionEngine with fallback and trade-off evaluation.
- capabilities/decision/service.py: DecisionService registered with orchestrator.
- 	ests/test_s28_decision.py and 	ests/test_s28_adversarial.py.
- docs/architecture/decisions/0018-s28-decision-capability.md: ADR-0018.

---

## [2.4.0] - 2026-09-08 - Sprint S27 (Reasoning Capability)
### Added
- core/contracts/reasoning.py: Propositional reasoning contracts, premises, inferences, validity checks.
- capabilities/reasoning/engine.py: Deductive and inductive reasoning engine.
- capabilities/reasoning/service.py: ReasoningService.
- docs/architecture/decisions/0017-s27-reasoning-capability.md: ADR-0017.

---

## [2.3.0] - 2026-09-08 - Sprint S26 (Comparison Capability)
### Added
- core/contracts/comparison.py: Comparative intelligence models and evaluation matrices.
- capabilities/comparison/engine.py: Pairwise and multi-attribute comparison engine.
- capabilities/comparison/service.py: ComparisonService.
- docs/architecture/decisions/0016-s26-comparison-capability.md: ADR-0016.

---

## [2.2.0] - 2026-09-06 - Sprint S25 (Evidence Synthesis)
### Added
- core/contracts/synthesis.py: Multi-source evidence synthesis contracts and conflict resolution schemas.
- capabilities/synthesis/: Synthesis engine and service.
- docs/architecture/decisions/0014-s25-evidence-synthesis.md: ADR-0014.

---

## [2.1.0] - 2026-09-06 - Sprint S24 (Evidence Layer)
### Added
- core/contracts/evidence.py: Structured claims, confidence scoring, provenance tracking.
- capabilities/evidence/: Evidence extraction engine and service.
- docs/architecture/decisions/0013-s24-evidence-layer.md: ADR-0013.

---

## [2.0.0] - 2026-09-06 - Sprint S23 (External Information)
### Added
- core/contracts/external_information.py: External information discovery and retrieval contracts.
- capabilities/external_information/: Discovery, bounded retrieval, and <untrusted_source_data> wrapping.
- docs/architecture/decisions/0012-s23-external-information-capability.md: ADR-0012.

---

## [vx1.f] - 2026-09-08 - Security Campaign (Sx1 Aggregate Hardening)
### Added
- Comprehensive cross-boundary adversarial test suites (	ests/test_sx1_*.py).
- Security policy verification, fail-closed enforcement, actor identity verification, and boundary validation.

---

## [1.12.0] - 2026-09-06 - Sprint S22 (Multi-Device Integration)
### Added
- End-to-end multi-device and presence integration validation.

---

## [1.11.0] - 2026-09-06 - Sprint S21 (Multi-Device Foundation)
### Added
- core/environment/: Multi-device foundation, DeviceIdentity, StateOrigin, runtime descriptors.

---

## [1.10.0] - 2026-09-06 - Sprint S20 (Identity & Security Plane)
### Added
- Security plane foundation and cryptographic identity models.

---

## [1.9.0] - 2026-09-06 - Sprint S19 (Interaction & Presence Model)
### Added
- Terminal presence rendering and session lifecycle management.

---

## [1.8.0] - 2026-09-06 - Sprint S18 (Human-in-the-Loop & Active Work Control)
### Added
- User intervention, approval checkpoints, and active work task suspension.

---

## [1.7.0] - 2026-09-06 - Sprint S17 (Technical Intelligence & Agentic Workflows)
### Added
- Work planning, task execution pipelines, and workflow orchestration.

---

## [1.6.0] - 2026-09-05 - Sprint S16 (Investigation Continuity)
### Added
- Multi-session investigation resumption and history indexing in SQLite.

---

## [1.5.0] - 2026-09-05 - Sprint S15 (Persistent Research Investigations)
### Added
- SQLite-backed research investigation repository (
av_investigations.db).

---

## [1.4.0] - 2026-09-05 - Sprint S14 (Memory to Context Integration)
### Added
- Dynamic memory context injection into active session state.

---

## [1.3.0] - 2026-09-05 - Sprint S13 (Memory Intelligence)
### Added
- Semantic indexing and relevance scoring for persistent memory items.

---

## [1.2.0] - 2026-09-05 - Sprint S12 (Personal Context Model)
### Added
- Personal context profile modeling and persistence schemas.

---

## [1.1.0] - 2026-09-05 - Sprint S11 (NAV v1 Foundation)
### Added
- Context manager contract, external integration architecture, and v1 baseline.

---

## [0.10.0] - 2026-09-04 - Sprint S10 (Research Continuity & Search Cache)
### Added
- Search cache layer, multi-provider query fallbacks, clean topic switching.

---

## [0.9.0] - 2026-09-04 - Sprint S9 (Real-World Testing & Usability)
### Added
- CLI interface and end-to-end usability validation.

---

## [0.8.0] - 2026-09-04 - Sprint S8 (Context Optimization & Integration)
### Added
- Unified memory and research context builder.

---

## [0.7.0] - 2026-09-04 - Sprint S7 (Research Capability)
### Added
- Web discovery with DuckDuckGo provider, bounded concurrent retrieval, provenance tracking.

---

## [0.6.0] - 2026-09-04 - Sprint S6 (Persistent Memory)
### Added
- capabilities/memory/repository.py: Storage-agnostic MemoryRepository base class.
- capabilities/memory/sqlite_repo.py: SQLite memory repository with automatic schema initialization.
- capabilities/memory/service.py: MemoryService with intent detection.

---

## [0.5.0] - 2026-09-04 - Sprint S5 (Model Router)
### Added
- Dynamic model router with cost, quality, and privacy policies.

---

## [0.4.0] - 2026-09-04 - Sprint S4 (Voice Pipeline)
### Added
- Local Whisper STT and pyttsx3 TTS interface integration.

---

## [0.3.0] - 2026-09-04 - Sprint S3 (AI Gateway & Cognition)
### Added
- Pluggable AI Gateway supporting Ollama and OpenAI providers.

---

## [0.2.0] - 2026-09-04 - Sprint S2 (Quality & Tooling)
### Added
- Ruff linter configuration, Mypy static typing configuration, structured logging, pytest harness.

---

## [0.1.0] - 2026-09-04 - Sprint S1 (Core Skeleton & Contracts)
### Added
- Base interfaces, core contracts, Orchestrator, and CapabilityRegistry.
