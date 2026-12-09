# 02 — Cognitive Capability Reuse Matrix (S23–S30)

## 1. Executive Summary
This document provides a technical evaluation of NAV milestones S23 through S30 for reuse in NAV's Initial Manifestation.
Each capability has been inspected for contract conformity, internal and external dependencies, statefulness, security policy enforcement, and test coverage.

### Key Architectural Finding
The S23–S30 capabilities are implemented as discrete, inspectable, and epistemologically honest primitives.
Capabilities S26 through S30 inherit from `core.contracts.capability.Capability` and can be invoked directly by `Orchestrator.route_request()`. S23 requires a lightweight adapter to conform to `Capability.invoke(Request)`, while S24 and S25 are domain services (`EvidenceService`, `EvidenceSynthesizer`) designed to be composed into research and reasoning workflows rather than exposed as standalone CLI actions.

---

## 2. Capability Reuse Matrix (S23–S30)

| Field | S23: Acquire | S24: Represent | S25: Synthesize | S26: Compare |
| :--- | :--- | :--- | :--- | :--- |
| **Milestone** | S23 (External Info) | S24 (Evidence Layer) | S25 (Synthesis Engine) | S26 (Comparison) |
| **Entry Point** | `capabilities/external_information/capability.py` (`ExternalInformationCapability`) | `capabilities/evidence/service.py` (`EvidenceService`) | `capabilities/evidence/synthesis.py` (`EvidenceSynthesizer`) | `capabilities/comparison/capability.py` (`ComparisonCapability`) |
| **Contract Types** | `ExternalInformationRequest`, `ExternalInformationResult`, `ExternalInformationItem` (`core/contracts/external_information.py`) | `Evidence`, `EvidenceRelation`, `EvidenceEvaluation`, `EvidenceTrace` (`core/contracts/evidence.py`) | `Finding`, `FindingState` (`core/contracts/finding.py`), `EvidenceRelation` | `ComparisonSubject`, `ComparisonDimension`, `DimensionEvaluation`, `ComparisonResult` (`core/contracts/comparison.py`) |
| **Input / Output** | In: `query: str`, `result_limit: int`<br>Out: `status: RetrievalStatus`, `items: list[ExternalInformationItem]` | In: `ExternalInformationResult`<br>Out: `list[Evidence]` stored in `EvidenceStore` | In: `evidence_ids: list[str]`, `claim: str`<br>Out: `Finding` (frozen dataclass) | In: `action` (`compare_findings`, `compare_evidence`, `compare_subjects`)<br>Out: `ComparisonResult` |
| **Dependencies** | Internal: `ProviderRegistry`<br>External: `httpx` (Wikipedia provider) | Internal: `EvidenceFactory`, `EvidenceStore`, `EvidenceEvaluator`, `EvidenceRelationDetector`<br>External: None | Internal: `EvidenceService`<br>External: None (No LLM, no NLP) | Internal: `ComparisonService`, `EvidenceService`<br>External: `AIGateway` (optional semantic comparison) |
| **State** | Stateless (providers may have transient caches) | In-memory instance state (`EvidenceStore` holds dicts of evidence and relations) | Stateless engine (reads state from `EvidenceService`) | Stateless engine (compares provided inputs or references S24 store) |
| **Invocation** | `ExternalInformationCapability.execute(action_data)` or `.acquire(request)` | Direct Python API: `EvidenceService.ingest_result()`, `evaluate()`, `record_relation()`, `trace()` | Direct Python API: `EvidenceSynthesizer.synthesize(evidence_ids, claim)` | `Orchestrator.route_request("comparison", Request(payload={"action": ...}))` |
| **Security Enforcement** | No self-authorization; input queries sanitized; `assert_honest()` integrity check | Internal domain layer; frozen dataclasses; no direct untrusted model inputs | Strict deterministic logic; no prompt injection surface; conflicts marked `CONTESTED` | Sx1 Orchestrator check (`comparison.*`); prompt isolates untrusted subject content |
| **Test Coverage** | `tests/test_s23_external_information.py` (22 tests) | `tests/test_s24_evidence.py` (28 tests) | `tests/test_s25_synthesis.py` (27 tests) | `tests/test_s26_comparison.py`, `tests/test_s26_adversarial.py` (17 tests) |
| **Reuse Assessment** | **Adapter Required:** Wrap `.execute()` into standard `Capability.invoke(Request) -> Response` | **Direct Domain Reuse:** Core data model for research provenance | **Direct Domain Reuse:** Ideal for multi-source conflict reconciliation | **Direct Reuse:** Fully conforms to `Capability` contract and Sx1 gating |
| **Identified Gaps** | Needs adapter for uniform `CapabilityRegistry` dispatch; provider rate-limiting | In-memory only; no SQLite persistence for evidence items across application restarts | Relies on upstream relations; does not dynamically extract relations from unstructured text | Requires S24 `EvidenceStore` population for `compare_evidence` action |

---

| Field | S27: Reason | S28: Decide | S29: Act | S30: Observe |
| :--- | :--- | :--- | :--- | :--- |
| **Milestone** | S27 (Reasoning) | S28 (Decision) | S29 (Action) | S30 (Observation) |
| **Entry Point** | `capabilities/reasoning/capability.py` (`ReasoningCapability`) | `capabilities/decision/capability.py` (`DecisionCapability`) | `capabilities/action/capability.py` (`ActionCapability`) | `capabilities/observation/capability.py` (`ObservationCapability`) |
| **Contract Types** | `ReasoningInput`, `ReasoningStep`, `ReasoningResult`, `ReasoningState` (`core/contracts/reasoning.py`) | `DecisionInput`, `DecisionAlternative`, `DecisionCriterion`, `DecisionResult` (`core/contracts/decision.py`) | `ActionRequest`, `ActionResult`, `ActionType`, `ActionState` (`core/contracts/action.py`) | `ObservationRequest`, `Observation`, `ObservationResult`, `ObservationState` (`core/contracts/observation.py`) |
| **Input / Output** | In: `question: str`, `inputs: list` or `findings: list` or `comparison`<br>Out: `ReasoningResult` | In: `question: str`, `objective: str`, `alternatives: list`, `criteria: list`<br>Out: `DecisionResult` | In: `action_type: str`, `target: str`, `parameters: dict`<br>Out: `ActionResult` | In: `subject: str`, `source: str`, `action_id: str`<br>Out: `ObservationResult` |
| **Dependencies** | Internal: `ReasoningService`<br>External: `AIGateway` (with deterministic fallback) | Internal: `DecisionService`, `DecisionEngine`<br>External: `AIGateway` (with deterministic fallback) | Internal: `ActionService`, `ActionEngine`<br>External: None | Internal: `ObservationService`, `ObservationEngine`<br>External: None |
| **State** | Stateless engine | Stateless engine | Stateless engine | In-memory state registry for observable test targets |
| **Invocation** | `Orchestrator.route_request("reasoning", Request(...))` | `Orchestrator.route_request("decision", Request(...))` | `Orchestrator.route_request("action", Request(...))` | `Orchestrator.route_request("observation", Request(...))` |
| **Security Enforcement** | Sx1 Orchestrator check; inputs isolated in prompts; gateway failure fails safe | Sx1 Orchestrator check; alternatives validated against hard constraints deterministically | Sx1 Orchestrator check; `AuthorizerFn` fail-closed; restricted to safe sinks (`ECHO`, `LOG`) | Sx1 Orchestrator check; treats external observed content strictly as untrusted data |
| **Test Coverage** | `tests/test_s27_reasoning.py`, `tests/test_s27_adversarial.py` (22 tests) | `tests/test_s28_decision.py`, `tests/test_s28_adversarial.py` (22 tests) | `tests/test_s29_action.py`, `tests/test_s29_adversarial.py` (28 tests) | `tests/test_s30_observation.py`, `tests/test_s30_adversarial.py` (27 tests) |
| **Reuse Assessment** | **Direct Reuse:** Solid structured reasoning foundation | **Direct Reuse:** Strong objective-driven decision engine | **Direct Reuse (Bounded):** Must remain restricted to safe side-effect sinks | **Direct Reuse:** Honest state verification primitive |
| **Identified Gaps** | Requires structured inputs; conversation runtime must format dialogue into premises | Does not trigger execution (by architectural design); requires caller to bridge to Action | Only supports `ECHO` and `LOG` actions; no desktop/system actions (by safety design) | State registry is mock-based; no real OS/system environment inspectors implemented |

---

## 3. High-Level Subsystems: Cognition, Research, Memory, Work

In addition to S23–S30, NAV v2.9 contains four high-level subsystems already integrated into `Orchestrator` and `InteractionLayer`:

1. **`CognitionCapability` (`capabilities/cognition/cognition.py`):**
   - Implements `Capability`.
   - Default conversational target in `InteractionLayer._handle_conversation()`.
   - Ingests user prompts, retrieves context from `DefaultContextManager`, interacts with `DefaultAIGateway`, and logs memories.
   - Tested in `tests/test_cognition.py`, `tests/test_cognition_memory.py`.
2. **`ResearchCapability` (`capabilities/research/capability.py`):**
   - Implements `Capability` and `ResearchCapabilityInterface`.
   - End-to-end multi-source research pipeline: query decomposition -> discovery (DuckDuckGo/Brave) -> concurrent HTTP retrieval & PDF extraction -> evidence extraction -> synthesis -> investigation persistence.
   - Dispatches progressive voice milestones (`VoiceProgressReporter`).
   - Tested in `tests/test_research.py`, `tests/test_s8_*.py`, `tests/test_s9_*.py`, `tests/test_s10_*.py`, `tests/test_s15_*.py`, `tests/test_s16_*.py`.
3. **`MemoryCapability` (`capabilities/memory/capability.py`):**
   - Implements `Capability` and `MemoryCapabilityInterface`.
   - Backed by `SQLiteMemoryRepository` (`nav_memory.db`).
   - Supports semantic search, categorization (`MemoryType`), importance ranking, and lifecycle states.
   - Tested in `tests/test_memory.py`, `tests/test_s13_memory_intelligence.py`, `tests/test_s14_memory_context_integration.py`.
4. **`WorkCapability` (`capabilities/work/capability.py`):**
   - Implements `Capability` and `WorkCapabilityInterface`.
   - Backed by `SQLiteWorkRepository` (`nav_work.db`).
   - Governs structured goal execution plans, step execution, pause/resume, human approval gates (`APPROVE`, `REJECT`), and human takeover (`TAKE_OVER`, `RETURN_CONTROL`).
   - Tested in `tests/test_s17_work.py`, `tests/test_s18_*.py`.

---

## 4. Architectural Synthesis & Recommendations for Initial Manifestation

1. **Keep S23–S30 Decoupled from Presentation:**
   - The desktop and web user interfaces must **not** invoke S23–S30 directly over HTTP/WebSocket.
   - Instead, the conversational runtime and research coordinator orchestrate these capabilities internally through the `Orchestrator`.
2. **Harmonize S23 with `Capability` Protocol:**
   - Provide a 15-line adapter class `ExternalInformationCapabilityAdapter(Capability)` so S23 can be registered directly into `CapabilityRegistry` under `"external_information"` alongside S26–S30.
3. **Preserve Epistemological Integrity:**
   - When the user asks complex research or comparison questions, the conversational runtime can assemble evidence via S23/S24, synthesize findings via S25, and structure comparative evaluations via S26/S27, providing full citation trails (`evidence_basis`) without hallucinated certainty.
