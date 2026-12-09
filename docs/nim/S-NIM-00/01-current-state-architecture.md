# 01 — Current-State Architecture Reconnaissance (NAV v2.9)

## 1. Executive Summary

This document records the factual, evidence-backed architecture of NAV at baseline commit `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`). All paths, classes, contracts, and test references have been verified directly against the repository tree.

### Implementation Status Classification

| Status | Meaning | Key Components in v2.9 |
| :--- | :--- | :--- |
| **Implemented** | Production code + passing unit/adversarial tests in `tests/` | `core/contracts/`, `core/orchestration/orchestrator.py`, `core/security/`, `core/context/`, `core/environment/`, `ai/`, `capabilities/*` (Cognition, Memory, Research, Work, S23–S30), `interfaces/interaction/`, `interfaces/voice/`, `interfaces/presence/` |
| **Partially Implemented** | Scaffolds or demo-only entry points without a unified server/daemon | Root demo scripts (`demo_s6.py`, `demo_s7.py`, `demo_s8.py`, `demo_s10.py`, `demo_s19.py`); `interfaces/text/__init__.py` (empty package placeholder); `ai/policies/__init__.py` (empty package placeholder); top-level `security/__init__.py` (empty placeholder; active code lives in `core/security/`) |
| **Documented / Proposed (Not Implemented)** | Formal specification or ADR exists, but deliberately deferred | Autonomous cyclic execution loop (`S28 -> S29 -> S30 -> S27`) specified in `docs/s32/cognitive-integration-contract-proposal.md`; Sx2 security evolution (`docs/Sx2-Future-Security-Evolution.md`); HTTP/WebSocket/SSE application server, web client, and desktop client |

---

## 2. Current-State Architecture Diagram

See also standalone Mermaid source: [`diagrams/current-state.mmd`](diagrams/current-state.mmd).

```mermaid
flowchart TB
    classDef impl fill:#e6f4ea,stroke:#137333,stroke-width:1.5px,color:#0d652d;
    classDef partial fill:#fef7e0,stroke:#b06000,stroke-width:1.5px,color:#8c4b00;
    classDef proposed fill:#f1f3f4,stroke:#5f6368,stroke-width:1.5px,stroke-dasharray: 5 5,color:#3c4043;

    subgraph Entry["Entry Points & Interfaces (interfaces/)"]
        DEMO["Demo Scripts (demo_s6..s19.py)"]:::partial
        VOICE_IF["VoiceInterface / InteractionVoiceAdapter\n(interfaces/voice/)"]:::impl
        PRESENCE["TerminalPresenceRenderer\n(interfaces/presence/)"]:::impl
        INT_LAYER["InteractionLayer & Session\n(interfaces/interaction/)"]:::impl
    end

    subgraph Core["Core Runtime & Security Plane (core/)"]
        ORCH["Orchestrator.route_request\n(core/orchestration/orchestrator.py)"]:::impl
        REG["CapabilityRegistry\n(core/capabilities/registry.py)"]:::impl
        SEC["SecurityService + PolicyEngine (Sx1)\n(core/security/)"]:::impl
        CTX["DefaultContextManager & ContextStore\n(core/context/)"]:::impl
        ENV["Device & Runtime Registry\n(core/environment/)"]:::impl
        CONTRACTS["16 Frozen Domain Contracts\n(core/contracts/)"]:::impl
    end

    subgraph CapCog["Cognitive Capabilities (S23-S30)"]
        S23["S23 ExternalInformationCapability\n(capabilities/external_information/)"]:::impl
        S24["S24 EvidenceService & Store\n(capabilities/evidence/)"]:::impl
        S25["S25 EvidenceSynthesizer\n(capabilities/evidence/synthesis.py)"]:::impl
        S26["S26 ComparisonCapability\n(capabilities/comparison/)"]:::impl
        S27["S27 ReasoningCapability\n(capabilities/reasoning/)"]:::impl
        S28["S28 DecisionCapability\n(capabilities/decision/)"]:::impl
        S29["S29 ActionCapability\n(capabilities/action/)"]:::impl
        S30["S30 ObservationCapability\n(capabilities/observation/)"]:::impl
        LOOP["Autonomous S28->S29->S30->S27 Loop\n(docs/s32/cognitive-integration-contract-proposal.md)"]:::proposed
    end

    subgraph CapSub["Core Domain Subsystems (capabilities/)"]
        COG["CognitionCapability\n(capabilities/cognition/cognition.py)"]:::impl
        RES["ResearchCapability & InvestigationService\n(capabilities/research/)"]:::impl
        MEM["MemoryCapability & MemoryService\n(capabilities/memory/)"]:::impl
        WORK["WorkCapability & WorkService\n(capabilities/work/)"]:::impl
    end

    subgraph AIPlane["AI Gateway & Routing (ai/)"]
        GW["DefaultAIGateway\n(ai/gateway/default_gateway.py)"]:::impl
        ROUTER["ModelRouter\n(ai/routing/router.py)"]:::impl
        OLLAMA["OllamaProvider\n(ai/providers/ollama_provider.py)"]:::impl
        OPENAI["OpenAIProvider\n(ai/providers/openai_provider.py)"]:::impl
    end

    subgraph Storage["Persistence Layer (SQLite & In-Memory)"]
        DB_MEM[("SQLite: nav_memory.db\n(SQLiteMemoryRepository)")]:::impl
        DB_RES[("SQLite: nav_investigations.db\n(SQLiteInvestigationRepository)")]:::impl
        DB_WORK[("SQLite: nav_work.db\n(SQLiteWorkRepository)")]:::impl
        MEM_CACHE["In-Memory Stores:\nContextStore, EvidenceStore, ResearchCache"]:::impl
    end

    DEMO --> INT_LAYER
    VOICE_IF --> INT_LAYER
    INT_LAYER --> PRESENCE
    INT_LAYER --> ORCH
    ORCH --> SEC
    ORCH --> REG
    REG --> COG & RES & MEM & WORK
    REG --> S23 & S26 & S27 & S28 & S29 & S30
    S23 --> S24 --> S25 --> S26 --> S27 --> S28
    S28 -.-> LOOP
    LOOP -.-> S29 & S30 & S27
    COG & RES & S26 & S27 & S28 & WORK --> GW
    GW --> ROUTER --> OLLAMA & OPENAI
    COG --> CTX
    CTX --> MEM
    MEM --> DB_MEM
    RES --> DB_RES
    WORK --> DB_WORK
```

---

## 3. Runtime Entry Points & Application Assembly

### 3.1 Absence of a Unified Application Server Entry Point

- **Fact:** `pyproject.toml` defines no `[project.scripts]` entry points, and no `main.py`, `app.py`, `server.py`, or `cli.py` exists in the tracked repository.
- **Current Assembly Pattern:** The system is assembled programmatically in tests and in the five root demonstration scripts (`demo_s6.py`, `demo_s7.py`, `demo_s8.py`, `demo_s10.py`, `demo_s19.py`) by instantiating:
  1. `CapabilityRegistry` (`core/capabilities/registry.py`)
  2. `SecurityService` (`core/security/service.py`)
  3. `Orchestrator(registry, security_service)` (`core/orchestration/orchestrator.py`)
  4. Domain capabilities registered into `CapabilityRegistry`
  5. `InteractionLayer(orchestrator)` (`interfaces/interaction/interaction_layer.py`)

### 3.2 High-Level Interaction Boundary (`interfaces/interaction/`)

`InteractionLayer` (`interfaces/interaction/interaction_layer.py`) is the highest-level implemented application facade:

- Accepts `InteractionInput(text, kind, timestamp, metadata)` (`interfaces/interaction/contracts.py`).
- Uses `CommandInterpreter` (`interfaces/interaction/commands.py`) to classify user utterances into `UserAction.SEND_MESSAGE` or goal-control actions (`PAUSE`, `RESUME`, `CANCEL`, `APPROVE`, `REJECT`, `PROVIDE_INPUT`, `TAKE_OVER`, `RETURN_CONTROL`, `REDIRECT`, `REQUEST_STATUS`).
- Routes conversational messages to `"cognition"` or `"research"` (when `"research"` or `"investigate"` appears in text) via `Orchestrator.route_request()`.
- Routes control actions to `"work"` via `WorkControlAdapter` (`interfaces/interaction/work_control.py`).
- Tracks `InteractionSession` (`interfaces/interaction/session.py`) state (`is_listening`, `is_thinking`, `is_speaking`, `focused_work_id`) and derives `NAVInteractionState` (`IDLE`, `LISTENING`, `THINKING`, `WORKING`, `WAITING_FOR_APPROVAL`, `WAITING_FOR_INPUT`, `PAUSED`, `RESPONDING`, `ERROR`).
- Tested in `tests/test_s19_*.py` (8 test files).

---

## 4. Internal Module Boundaries & Dependency Direction

The codebase consists of 238 Python files across 5 top-level packages plus `tests/` and root demos:

| Package | File Count | Responsibility | Outbound Internal Dependencies |
| :--- | :---: | :--- | :--- |
| `core/contracts/` | 17 | 16 domain contract modules + `__init__.py`. Pure standard-library dataclasses/Enums/ABCs/Protocols. | None (Zero internal/external dependencies) |
| `core/capabilities/` | 2 | `CapabilityRegistry`: registers and resolves `Capability` instances by unique name. | `core.contracts.capability` |
| `core/security/` | 4 | `PolicyEngine`, `PolicyRule`, `SecurityEventLog`, `SecurityService`. | `core.contracts.security` |
| `core/orchestration/` | 2 | `Orchestrator.route_request(target_capability, request)`. Enforces Sx1 security before capability dispatch. | `core.capabilities.registry`, `core.contracts.*`, `core.security.service` |
| `core/context/` | 5 | `ContextStore`, `DefaultContextManager`, `MemoryContextIntegrator`. | `core.contracts.context`, `core.contracts.memory` |
| `core/environment/` | 3 | `DeviceRegistry`, `RuntimeRegistry`, `EnvironmentIdentity` (S21 multi-device foundation). | `core.contracts.environment` |
| `ai/` | 12 | `DefaultAIGateway`, `ModelRouter`, `OllamaProvider`, `OpenAIProvider`. | `core.contracts.ai`, `core.log` |
| `capabilities/` | 75 | 11 capability packages (`cognition`, `memory`, `research`, `work`, `external_information`, `evidence`, `comparison`, `reasoning`, `decision`, `action`, `observation`). | `core.contracts.*`, `core.context.*`, `core.log` |
| `interfaces/` | 31 | `interaction`, `presence`, `voice`, `text` (placeholder). | `core.contracts.*`, `core.orchestration.orchestrator` |

### Strict Architectural Invariants Verified by Tests

- **Interfaces never import AI providers or invoke capabilities directly:** Verified by `tests/test_voice_interface.py::TestVoicePipelineArchitecturalGuarantees`.
- **Capabilities do not self-authorize:** Verified by `tests/test_s23_external_information.py::TestSecurityBoundary`.
- **Deep-copy payload isolation at Orchestrator boundary:** `Orchestrator.route_request` performs `copy.deepcopy(request.payload)` before actor sanitization to defeat TOCTOU mutation attacks (`tests/test_sx1_1_identity_authority.py`, `tests/test_sx1_f_campaign_gh.py`).

---

## 5. Security Enforcement Plane (`core/security/`)

- **Single Enforcement Point:** `Orchestrator.route_request()` (`core/orchestration/orchestrator.py:24-135`).
- **Actor Sanitization (Sx1.1 / Sx1.3):**
  - Only the singleton `SYSTEM_ACTOR` object (`core/contracts/security.py`) retains `ActorType.SYSTEM` and `trust_level=100`.
  - Any forged `ActorIdentity` with `ActorType.SYSTEM` or any raw dict claiming `"system"` is downgraded to `ActorType.USER` with `trust_level=0`.
  - Missing `_actor` defaults to `ActorIdentity(actor_id="anonymous", actor_type=ActorType.USER, trust_level=0)`.
- **Authorization & Human-in-the-Loop Gate:**
  - `SecurityService.authorize(actor, action, resource)` evaluates `PolicyEngine` rules (`ALLOW`, `DENY`, `REQUIRE_APPROVAL`).
  - `DENY` or unhandled exceptions fail closed immediately with `Response(success=False)`.
  - `REQUIRE_APPROVAL` halts dispatch unless `_security_approved=True` is explicitly present in the payload.
  - Verified actor is injected into `request.payload["_security_actor"]` for downstream audit/ownership checks.
- **Important Service-Boundary Finding (Documented in `tests/test_sx1_4_service_boundary.py`):**
  - Direct Python calls to `WorkService`, `MemoryService`, or `Capability.invoke()` bypass `Orchestrator.route_request()`. Therefore, the future Application API must route all client requests exclusively through `Orchestrator.route_request()` (or enforce equivalent Sx1 authorization at the API/service boundary).

---

## 6. Persistence Boundaries

| Store | Backing Technology | Source Location | Scope & Lifecycle |
| :--- | :--- | :--- | :--- |
| **Memory Repository** | SQLite (`nav_memory.db` default via `NAV_MEMORY_DB_PATH`) | `capabilities/memory/sqlite_repo.py` (`SQLiteMemoryRepository`) | Persistent across restarts; stores `MemoryRecord` with semantic metadata (`MemoryType`, `Importance`, `Confidence`, `LifecycleStatus`). |
| **Investigation Repository** | SQLite (`nav_investigations.db` or `:memory:`) | `capabilities/research/investigation/sqlite_repo.py` (`SQLiteInvestigationRepository`) | Persistent across restarts when given file path; stores `Investigation`, `Hypothesis`, `InvestigationActivity`, and linked `ResearchResult` blobs. |
| **Work Repository** | SQLite (`nav_work.db` or `:memory:`) | `capabilities/work/sqlite_repo.py` (`SQLiteWorkRepository`) | Persistent across restarts; stores `Work`, `WorkPlan`, `WorkStep`, `WorkActivity`, and actor ownership metadata. |
| **Context Store** | In-memory Python dict | `core/context/store.py` (`ContextStore`) | Transient per-process; holds `UserContext`, `SessionContext`, `ConversationContext` (bounded to `max_turns=20`), `ResearchSessionContext`, and `PersonalContext`. |
| **Research Context & Cache** | In-memory Python dicts | `capabilities/research/context_store.py`, `capabilities/research/cache.py` | Transient per-process; stores recent `ResearchResult` objects for follow-up continuity and TTL query caching. |
| **Evidence Store** | In-memory Python dicts | `capabilities/evidence/store.py` (`EvidenceStore`) | Transient per-instance; holds `Evidence`, `EvidenceRelation`, and `EvidenceEvaluation` history. |

---

## 7. External Provider Dependencies

| Domain | Abstraction / Protocol | Implemented Providers | Configuration / Dependencies |
| :--- | :--- | :--- | :--- |
| **LLM / AI Completion** | `AIGateway` (`core/contracts/ai.py`), `AIProvider` (`ai/providers/base.py`) | `OllamaProvider` (`ai/providers/ollama_provider.py`), `OpenAIProvider` (`ai/providers/openai_provider.py`) | `httpx`; configured via `NAV_AI_PROVIDER`, `NAV_OLLAMA_URL`, `NAV_OLLAMA_MODEL`, `NAV_OPENAI_API_KEY`, `NAV_OPENAI_MODEL` |
| **Web Search Discovery** | `SearchProvider` (`core/contracts/research.py`) | `DuckDuckGoSearchProvider`, `BraveSearchProvider`, `MockSearchProvider`, `SearchRouter` (`capabilities/research/providers/`) | `ddgs`, `httpx`; configured via `NAV_SEARCH_PROVIDER`, `BRAVE_API_KEY` |
| **Content & PDF Retrieval** | `SourceRetriever` (`core/contracts/research.py`) | `HttpxRetriever`, `MockRetriever` (`capabilities/research/retrieval.py`) | `httpx`, `pypdf` |
| **External Info (S23)** | `ExternalInformationProvider` (`capabilities/external_information/provider_protocol.py`) | `WikipediaProvider`, `StaticInformationProvider` | `httpx` (MediaWiki REST API) |
| **Speech-to-Text (STT)** | `SpeechToText` (`interfaces/voice/contracts.py`) | `WhisperSTT` (`faster-whisper`), `MockSTT` (`interfaces/voice/stt/`) | Optional extra `faster-whisper`, `sounddevice`, `numpy`; `NAV_STT_PROVIDER` |
| **Text-to-Speech (TTS)** | `TextToSpeech` (`interfaces/voice/contracts.py`) | `Pyttsx3TTS` (`pyttsx3`), `MockTTS` (`interfaces/voice/tts/`) | Optional extra `pyttsx3`; `NAV_TTS_PROVIDER` |

---

## 8. Architectural Implications for Initial Manifestation

1. **Preserve `Orchestrator` + `CapabilityRegistry` + `SecurityService`:** This triad is rock-solid, type-safe, and hardened against 36 adversarial test suites. It should remain the core execution spine.
2. **Reuse `InteractionLayer` Patterns, Evolve Session & Streaming:** `InteractionLayer` already separates user input interpretation from capability dispatch and tracks `NAVInteractionState`, but it is single-session, synchronous, and lacks token streaming or persisted multi-turn conversation storage.
3. **Bridge Transient Context to Persistent Storage:** While `MemoryRepository`, `InvestigationRepository`, and `WorkRepository` have SQLite backends, `ConversationContext` (`core/context/store.py`) and `EvidenceStore` (`capabilities/evidence/store.py`) are currently in-memory only.