# NAV Current Architecture Reconstruction (S31.2)

## 1. Executive Summary & Drift Analysis

The top-level architectural documentation (`docs/architecture.md`) currently describes NAV **v0.9**, a three-part assistant model (Cognition, Memory, Research) routed through a voice/CLI boundary.

Through static inspection and commit verification, the **actual implementation is at v2.7** (Commit `0a642ca`). The architecture has evolved into a modular, contract-driven, capability-subsystem topology governed by synchronous capability dispatch and Sx1 security policy evaluation.

### Key Contrast: Documented vs. Actual

| Dimension | Documented Architecture (`docs/architecture.md` v0.9) | Actual Implemented Architecture (v2.7 / S30) |
| :--- | :--- | :--- |
| **System Topology** | Central Orchestrator routing to Cognition + Research | Security-enforcing Orchestrator routing to a dynamic `CapabilityRegistry` |
| **Cognitive Core** | Single `CognitionCapability` calling `AIGateway` | 8 discrete capabilities: `external_information`, `evidence`, `comparison`, `reasoning`, `decision`, `action`, `observation` |
| **Security Layer** | Mentioned as conceptual layer above Memory | First-class `PolicyEngine`, `ActorIdentity`, fail-closed authorizers, and `SecurityService` (Sx1) |
| **Persistence** | SQLite memory service only | Multiple discrete SQLite repositories (`nav_memory.db`, `nav_work.db`, `nav_investigations.db`) plus in-memory stores |
| **Multi-Device / Env** | Absent | First-class `core/environment/` models (`RuntimeDescriptor`, `DeviceIdentity`, `StateOrigin`) |

---

## 2. Reconstructed Architectural Topology

```text
+-----------------------------------------------------------------------------+
| INTERFACES                                                                  |
| CLI / Client            Presence Renderer          Voice (Whisper/pyttsx3)  |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
| CORE RUNTIME & SECURITY PLANE                                               |
|                                                                             |
|  +-----------------------+          +------------------------------------+  |
|  |   NAV Orchestrator    | -------> |       Security Service (Sx1)       |  |
|  +-----------+-----------+          |     PolicyEngine / Fail-Closed     |  |
|              |                      +------------------------------------+  |
|              v                                                              |
|  +-----------------------+          +------------------------------------+  |
|  |  Capability Registry  |          |     ContextStore / ContextMgr      |  |
|  +-----------+-----------+          |     Device / Identity Registry     |  |
|              |                      +------------------------------------+  |
+--------------+--------------------------------------------------------------+
               |
               +---------------------------------------+
               |                                       |
               v                                       v
+------------------------------------+  +-------------------------------------+
| COGNITIVE CAPABILITIES             |  | SPECIALIZED SUBSYSTEMS              |
|                                    |  |                                     |
| [S23] External Information         |  | [Memory Service]                    |
|   |                                |  |   |                                 |
|   v                                |  |   v                                 |
| [S24] Evidence Layer               |  |   SQLite (nav_memory.db)            |
|   |                                |  |                                     |
|   v                                |  | [Research Pipeline]                 |
| [S25] Evidence Synthesis           |  |   |                                 |
|   |                                |  |   v                                 |
|   v                                |  |   SQLite (nav_investigations.db)    |
| [S26] Comparison Engine            |  |                                     |
|   |                                |  | [Work Execution]                    |
|   v                                |  |   |                                 |
| [S27] Reasoning Engine             |  |   v                                 |
|   |                                |  |   SQLite (nav_work.db)              |
|   v                                |  +-------------------------------------+
| [S28] Decision Engine              |
|   : (Optional decision_id)         |  +-------------------------------------+
|   v                                |  | AI SUBSYSTEM                        |
| [S29] Action Engine (Bounded)      |  |                                     |
|   : (Optional action_id)           |  |   Default AI Gateway                |
|   v                                |  |   Model Router (Privacy/Cost)       |
| [S30] Observation Engine (Bounded) |  |   Providers: Ollama, OpenAI         |
+------------------------------------+  +-------------------------------------+
```

> **Note:** For pure Mermaid graph notation, refer to [`architecture-diagram.md`](architecture-diagram.md).

---

## 3. Structural Subsystem Breakdown

### 3.1 Core Contracts (`core/contracts/`)
The architectural backbone consists of 16 typed, frozen contracts with zero third-party dependencies outside the Python standard library:

- **`capability.py`:** Base abstract class `Capability`, standard `Request(request_id, payload)`, and `Response(request_id, data, success, error)`.
- **`security.py`:** `ActorIdentity`, `ActorType`, `AuthorizationRequest`, `AuthorizationDecision`, `SecurityEvent`.
- **`action.py`:** `ActionRequest`, `ActionResult`, `ActionState`, `ActionType`.
- **`observation.py`:** `ObservationRequest`, `Observation`, `ObservationResult`, `ObservationState`, `ObservationSource`.
- **`decision.py`, `reasoning.py`, `comparison.py`, `evidence.py`, `external_information.py`:** Data structures governing upstream cognitive transitions.
- **`context.py`, `environment.py`, `work.py`, `research.py`, `memory.py`, `ai.py`, `finding.py`:** Supporting runtime, storage, and domain models.

### 3.2 Security Plane (`core/security/`)
- Enforces access control before capability invocation inside `core/orchestration/orchestrator.py`.
- Evaluates `AuthorizationRequest` using `PolicyEngine` against `PolicyRule` patterns.
- **Default system posture:** **Fail-closed**. Unknown actors or missing permissions evaluate to `DENY`.

### 3.3 AI Gateway Plane (`ai/`)
- Abstracted behind the `AIGateway` protocol.
- Capabilities request text generation or chat completion via generic `AIRequest`.
- Dynamic model selection mediated by `ModelRouter` evaluating cost, speed, context window, and local privacy constraints.

---

## 4. Execution Paths & Communication Flow

### Standard Invocations
1. **Interface to Orchestrator:** User client sends a command to `Orchestrator.route_request(target_capability, request)`.
2. **Security Interception:** The orchestrator extracts actor identity from metadata and calls `SecurityService.authorize()`.
3. **Dispatch:** If authorized, the target capability is resolved from `CapabilityRegistry` and `capability.invoke(request)` is executed.
4. **Execution:** The capability service processes the request, optionally invoking internal engines, repositories, or external providers.
5. **Response:** A typed `Response` is returned to the caller.

### Critical Execution Boundary
> Capabilities communicate through **in-memory data contracts**. There is no message bus, no async event broker, and no autonomous background runner. All execution is synchronous and request-driven.