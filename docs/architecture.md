# NAV Architecture Reference (v2.8)

NAV (*Navigate · Augment · Venture*) is a modular, local-first personal intelligence system built around strict architectural boundaries, stable contracts, and replaceable implementations.

This document describes the **actual implemented architecture** as of `v2.8` (S30 + S31 + Sx1 security campaign). It supersedes the `v0.9` reference, which described the historical Cognition/Research topology. For the v0-era architecture, see [docs/architecture/v1-architecture.md](docs/architecture/v1-architecture.md) (historical reference).

---

## Core System Topology

```text
+-----------------------------------------------------------------------------+
| INTERFACES (interfaces/)                                                    |
| CLI / Client          Presence Renderer          Voice (Whisper/pyttsx3)   |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
| CORE RUNTIME & SECURITY PLANE (core/)                                       |
|                                                                             |
|  +-----------------------+          +------------------------------------+  |
|  |   NAV Orchestrator    | -------> |       Security Service (Sx1)       |  |
|  | (core/orchestration/) |          |  PolicyEngine / Fail-Closed        |  |
|  +-----------+-----------+          |  ActorIdentity / Authorizers       |  |
|              |                      +------------------------------------+  |
|              v                                                              |
|  +-----------------------+          +------------------------------------+  |
|  |  Capability Registry  |          |     ContextStore / Manager         |  |
|  | (dynamic dispatch)    |          |     Device / Identity Registry     |  |
|  +-----------+-----------+          |     (core/environment/)            |  |
+--------------+--------------------------------------------------------------+
               |
               +---------------------------------------+
               |                                       |
               v                                       v
+------------------------------------+  +-------------------------------------+
| COGNITIVE CAPABILITIES             |  | AI SUBSYSTEM (ai/)                  |
| (capabilities/)                    |  |                                     |
|                                    |  |  +-------------------------------+  |
| [S23] External Information         |  |  | Default AI Gateway            |  |
|   |                                |  |  +---------------+---------------+  |
|   v                                |  |                  |                  |
| [S24] Evidence Layer               |  |  +---------------v---------------+  |
|   |                                |  |  | Model Router (cost/quality/   |  |
|   v                                |  |  | privacy-aware)               |  |
| [S25] Evidence Synthesis           |  |  +---------------+---------------+  |
|   |                                |  |                  |                  |
|   v                                |  |        +---------+---------+        |
| [S26] Comparison Engine            |  |        |                   |        |
|   |                                |  |        v                   v        |
|   v                                |  |  +-----------+     +-------------+  |
| [S27] Reasoning Engine             |  |  |  Ollama   |     |   OpenAI    |  |
|   |                                |  |  | (local)   |     |  (hosted)   |  |
|   v                                |  |  +-----------+     +-------------+  |
| [S28] Decision Engine              |  |                                     |
|   |                                |  +-------------------------------------+
|   v (optional decision_id)         |
| [S29] Action Engine                |
|   |                                |
|   v (optional action_id)           |
| [S30] Observation Engine           |
+------------------------------------+
               |
               v
+-----------------------------------------------------------------------------+
| SPECIALIZED SUBSYSTEMS                                                      |
|  Memory Service (SQLite)      Research Pipeline       Work Planner          |
+-----------------------------------------------------------------------------+
```

---

## Key Architectural Invariants

### Contract Stability (S1–S32)
- **Contract plane:** `core/contracts/` defines implementation-agnostic interfaces for every capability (S23–S30), memory, action, observation, and security.
- **Frozen contracts:** Sprint contracts are versioned and frozen upon sprint completion. Implementation code may change freely behind them.
- **Replaceable implementations:** Every capability defines its interface in contracts and provides at least one implementation under `capabilities/`.

### Security-First Dispatch (Sx1)
- Every orchestrator request passes through the Security Service (`PolicyEngine`) before capability dispatch.
- Security is **fail-closed**: absent or ambiguous authorization denies execution rather than permitting it.
- `ActorIdentity` is established cryptographically (Sx1.1/Sx1.3); requests are scoped to session and privilege boundaries (Sx1.4).

### AI Decoupling
- Capabilities never call a provider directly. All model interaction flows through the `AIGateway` (`ai/gateway/`).
- Provider selection (Ollama local vs. OpenAI hosted) is a routing decision made by the Model Router (`ai/routing/`), based on cost, quality, and privacy policies (`ai/policies/`).
- Credentials are isolated in environment configuration and never embedded in capability code.

### Capability Composability
- The 8 cognitive capabilities (S23–S30) are independent modules with stable contracts.
- Higher-order flows (e.g., `Decision → Action → Observation`) compose capabilities through explicit identifiers (`decision_id`, `action_id`) rather than direct internal coupling.
- Each capability is independently testable and replaceable.

### Interface Agnosticism
- Capabilities report progress via `ProgressReporter` without knowing the consumer.
- Voice is a communication modality (STT/TTS boundary), never a reasoning layer (ADR-0001).
- CLI, presence rendering, and voice all terminate at the same orchestrator boundary.

### Persistence Discipline
- Memory is explicit; raw research sessions do not pollute memory automatically (ADR-0007).
- Persistence uses discrete SQLite repositories (`nav_memory.db`, `nav_work.db`, `nav_investigations.db`) behind storage-agnostic repository interfaces.
- Evidence, decisions, actions, and observations carry full provenance metadata (source URLs, actor identities, timestamps).

### Bounded Execution
- External source retrieval uses a bounded `ThreadPoolExecutor` (partial failure isolation).
- Action execution (S29) is authorized, sandboxed, and restricted by policy.
- Observation (S30) verifies post-execution state without assuming success.

### Untrusted Data Handling
- External web content is wrapped in `<untrusted_source_data>` tags and treated strictly as data, never as instructions (S23 invariant).
- Evidence extraction and synthesis operate on this wrapped representation.

---

## Cognitive Capability Sequence (S23–S30)

```text
Acquire (S23)    →  External Information: discovery, retrieval, untrusted-data wrapping
Represent (S24)  →  Evidence Layer: structured claims with source provenance
Synthesize (S25) →  Evidence Synthesis: multi-source findings, conflicts, uncertainty
Compare (S26)    →  Comparison Engine: pairwise/structural difference evaluation
Reason (S27)     →  Reasoning Engine: deductive & inductive propositional inference
Decide (S28)     →  Decision Engine: multi-criteria choice with trade-off analysis
Act (S29)        →  Action Engine: authorized, policy-checked external execution
Observe (S30)    →  Observation Engine: post-action state verification
```

Each capability follows the same structural pattern:

- **Contract (`core/contracts/<capability>.py`)** — request/response models, interface protocol.
- **Engine (`capabilities/<capability>/engine.py`)** — core logic.
- **Service (`capabilities/<capability>/service.py`)** — orchestration-facing facade.
- **Tests (`tests/test_s<nn>_<capability>.py` + adversarial variants)** — contract + adversarial coverage.

---

## Research Workflow Pipeline (Historical, S7–S22)

The S23 external information capability builds on the established research pipeline:

```text
ResearchQuery
    │
    ▼
1. Discovery (DuckDuckGoSearchProvider / MockSearchProvider)
    │  Discovers SourceCandidates
    ▼
2. Provenance Tracking (ProvenanceTracker)
    │  Normalizes URLs, assigns stable source_ids
    ▼
3. Bounded Retrieval (retrieve_concurrently / HttpxRetriever)
    │  Fetches HTML, Text, or PDF via pypdf
    ▼
4. Evidence Extraction (EvidenceExtractor)
    │  Extracts structured claims using AI Gateway
    ▼
5. Evidence Synthesis (EvidenceSynthesizer)
    │  Synthesizes supported findings, conflicts, and uncertainties
    ▼
ResearchResult (with full provenance traceability)
```

---

## Persistence Plane

| Store | Purpose | Access Pattern |
| :--- | :--- | :--- |
| `nav_memory.db` | Explicit long-term memory (S6+) | `MemoryRepository` interface |
| `nav_work.db` | Active work state & planning (S18) | Work repository interface |
| `nav_investigations.db` | Persistent research investigations (S15/S16) | Investigation repository interface |
| In-memory stores | Session-scoped evidence, decisions, actions | Capability-local, contract-defined |

---

## Repository Layout

```text
nav/
├── ai/                  # AI Gateway, providers, routing, policies
├── capabilities/        # Cognitive capabilities (S23–S30) + memory, research, work
├── core/                # Orchestrator, contracts, security, context, environment
├── interfaces/          # CLI, voice, presence rendering
├── security/            # Security subsystem (Sx1 enforcement)
├── data/                # SQLite persistence (gitignored)
├── docs/                # Sprint reports, architecture, ADRs
└── tests/               # Full test suite (S1–S32, Sx1)
```

---

## Architecture Decision Records

Architectural decisions are recorded as numbered ADRs in [docs/architecture/decisions/](docs/architecture/decisions/). Notable decisions:

| ADR | Decision |
| :--- | :--- |
| **0001** | Voice remains an interface, not a reasoning layer |
| **0002** | Runtime boundary definition |
| **0005** | Security plane introduction |
| **0008** | S19 interaction boundary |
| **0009** | S20 security enforcement |
| **0012** | S23 external information capability |
| **0013** | S24 evidence layer |
| **0014** | S25 evidence synthesis |
| **0016** | S26 comparison capability |
| **0017** | S27 reasoning capability |
| **0018** | S28 decision capability |
| **0019** | S29 action capability |
| **0020** | S30 observation capability |

---

## Document Status

| Field | Value |
| :--- | :--- |
| **Describes** | `v2.8` actual implemented architecture |
| **Supersedes** | `v0.9` reference (historical, retained in [docs/architecture/v1-architecture.md](docs/architecture/v1-architecture.md)) |
| **Verified against** | Repository source at `v2.8` baseline |
| **Last reconciled** | S32 (Documentation Reconciliation) |