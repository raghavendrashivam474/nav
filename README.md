# NAV — Navigate · Augment · Venture

**Persistent personal intelligence that understands context, investigates and builds, remembers what matters, and remains useful across time.**

---

## What is NAV?

NAV is a modular personal intelligence system. It is not a single-purpose chatbot or a voice-wrapper around an LLM. It is an evolving architecture of explicit, composable cognitive capabilities designed to acquire information, reason over it, act on conclusions, and observe the results — persistently, across sessions and contexts.

NAV's capabilities are defined by **stable contracts** and **replaceable implementations**, meaning the system can evolve its internals — including AI providers, models, and infrastructure — without breaking the boundaries that other components depend on.

---

## North Star

> Persistent personal intelligence that understands context, investigates/builds, remembers what matters, and remains useful across time.

NAV is moving toward a future where it maintains continuity across:

```text
Context → Memory → Identity → Environment → Device → Runtime → Continuity
```

Some of these layers are implemented today. Others represent the architectural direction of the project. The current implementation status of each layer is documented in the sprint completion reports under [docs/](docs/).

---

## Current State

| Field | Value |
| :--- | :--- |
| **Version** | `v2.8` |
| **Latest Frozen Sprint** | S31 — Project Introspection & Architectural Reconnaissance |
| **Current Active Sprint** | S32 — Engineering Hardening & Baseline Stabilization |
| **Baseline Tag** | `v2.8` |
| **Status** | **STABILIZING · HARDENING · AUDITED** |

---

## Cognitive Architecture

NAV's cognitive capabilities follow an explicit eight-stage trajectory, each delivered as a discrete sprint with its own contract, implementation, and test suite:

```text
Acquire (S23)    — External Information Discovery & Retrieval
   ↓
Represent (S24)  — Structured Evidence Representation
   ↓
Synthesize (S25) — Multi-Source Synthesis & Conflict Resolution
   ↓
Compare (S26)    — Comparative Intelligence & Difference Evaluation
   ↓
Reason (S27)     — Deductive & Inductive Propositional Reasoning
   ↓
Decide (S28)     — Multi-Criteria Choice & Trade-off Evaluation
   ↓
Act (S29)        — Authorized, Sandboxed External Action Execution
   ↓
Observe (S30)    — State Verification & Execution Outcome Observation
```

Each capability is a self-contained module with a defined interface under `core/contracts/` and an implementation under `capabilities/`. Capabilities compose into higher-order cognitive flows while maintaining strict boundary decoupling.

### Conceptual System Overview

```text
                          NAV
                           │
                    NAV Core / Runtime
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
    Capabilities      AI Gateway        Security
    (S23 – S30)      (model-agnostic)   (Sx1)
         │                 │                 │
         │          Provider / Model         │
         │            Abstraction            │
         │                                   │
         └───────────────┬───────────────────┘
                         │
                   Cognitive Flow
   Acquire → Represent → Synthesize → Compare
           → Reason → Decide → Act → Observe
```

> **Note:** This diagram represents real architectural boundaries present in the repository. It is not aspirational — the components shown exist as implemented modules. See [docs/architecture/](docs/architecture/) for detailed design decisions.

---

## Architecture Principles

NAV is built on a small set of non-negotiable design principles:

- **Stable contracts over stable implementations.** Interfaces between capabilities are versioned and frozen upon sprint completion. The code behind them may change freely.
- **Modular capabilities.** Each cognitive capability is an independent module. No capability should require intimate knowledge of another's internals.
- **Replaceable AI layer.** NAV is model-agnostic. AI providers and models are routed through the AI Gateway and can be swapped without modifying capability logic.
- **Explicit security boundaries.** Authority, trust, and data access are governed by the security architecture (see below), not by convention.
- **Hybrid and evolvable technology.** NAV does not commit permanently to a single framework, runtime, or infrastructure choice. Technology decisions are revisited as the system grows.

---

## Security

NAV includes an explicit security and authority architecture, delivered through the **Sx1 Blackbox** security sequence:

- **Identity & Authority (Sx1.1):** Cryptographic actor identities, role verification, and policy assertions.
- **Capability Boundary Hardening (Sx1.2):** Strict execution sandboxing and boundary validation.
- **Provenance & Authentication (Sx1.3):** Tamper-evident message tracing and credential verification.
- **Service & Execution Hardening (Sx1.4):** Rate limits, session scoping, and privilege separation.
- **Cross-Boundary Campaign (Sx1.F):** Comprehensive adversarial security validation.

For detailed security architecture, threat models, and authority specifications, see:

- [docs/sx1.1/](docs/sx1.1/) through [docs/sx1.f/](docs/sx1.f/)
- [docs/architecture/decisions/](docs/architecture/decisions/)

> **Note:** Future security work (Sx2 and beyond) is part of the project backlog but is **not yet implemented**. Do not assume capabilities beyond Sx1 are currently enforced.

---

## AI Architecture

NAV's AI integration is handled through an **AI Gateway** located in `ai/gateway/` that abstracts provider and model selection away from capability logic.

### Key Properties

- **Model-agnostic.** Capabilities do not call a specific model directly. They request cognitive operations through the gateway (`AIGateway`).
- **Provider-replaceable.** Switching between local (Ollama) and hosted providers (OpenAI, Anthropic) is a configuration change, not a code change.
- **Credential-isolated.** API keys and provider credentials are managed through environment configuration and are never embedded in capability code.

### Configuration

Configure provider parameters via environment variables or a local `.env` configuration:

```bash
NAV_AI_PROVIDER="openai"         # e.g., "openai", "ollama", "mock"
NAV_AI_MODEL="gpt-4o"            # e.g., model identifier
NAV_AI_API_KEY="sk-..."          # required for hosted providers
NAV_AI_BASE_URL="http://..."     # required for local/self-hosted providers
```

For integration details, see:

- [ai/](ai/) — Gateway, Provider, Policy, and Routing implementations
- [docs/architecture/](docs/architecture/) — Architectural specifications

---

## Development

### Prerequisites

- Python >= 3.10 (Python 3.10, 3.11, or 3.12)
- Virtual environment manager (`venv`)

### Setup

```bash
git clone <repository-url>
cd nav

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\Activate.ps1     # Windows (PowerShell)

# Install package with development and optional voice dependencies
pip install -e ".[dev,voice]"
```

### Tests

```bash
# Run the complete test suite
pytest

# Run tests with verbose output
pytest -v
```

The test suite validates all frozen sprint contracts (S1–S30, Sx1). Tests requiring live external AI credentials are automatically skipped when credentials are not configured.

### Linting and Formatting

```bash
# Check code style and imports
ruff check .

# Check code formatting
ruff format --check .

# Auto-format codebase
ruff format .
```

### Type Checking

```bash
# Run static type analysis across all source files
mypy .
```

---

## Project Evolution

NAV has evolved through several major phases:

| Phase | Focus | Status |
| :--- | :--- | :--- |
| **NAV v0 (S1–S10)** | Core runtime, memory, search, voice, and early capability experiments | Historical / Superseded |
| **NAV v1 (S11–S22)** | Identity plane, multi-device, presence, context modeling, human control | Complete / Reference |
| **NAV v2 (S23–S30)** | Explicit modular cognitive capability sequence (Acquire through Observe) | Complete / Frozen |
| **Sx1 Blackbox** | Security, identity, and authority boundary hardening | Complete / Frozen |
| **S31** | Comprehensive project introspection and architectural reconnaissance | Complete / Frozen |
| **S32** | Production typing hardening, test hygiene, documentation reconciliation | Active |
| **Continuity layers** | Context, Memory, Identity, Environment, Device, Runtime | In progress / Future |

---

## Sprint Status

| Sprint | Capability / Milestone | Status |
| :--- | :--- | :--- |
| **S23** | Acquire (External Information) | Complete / Frozen |
| **S24** | Represent (Evidence Representation) | Complete / Frozen |
| **S25** | Synthesize (Evidence Synthesis) | Complete / Frozen |
| **S26** | Compare (Comparative Intelligence) | Complete / Frozen |
| **S27** | Reason (Propositional Reasoning) | Complete / Frozen |
| **S28** | Decide (Decision Engine) | Complete / Frozen |
| **S29** | Act (Action Execution & Sandbox) | Complete / Frozen |
| **S30** | Observe (Observation Engine) | Complete / Frozen |
| **Sx1** | Security Blackbox (Sx1.1–Sx1.F) | Complete / Frozen |
| **S31** | Project Introspection & Reconnaissance | Complete / Frozen |
| **S32** | Engineering Hardening & Baseline Stabilization | Active Sprint |

---

## Documentation

| Resource | Location |
| :--- | :--- |
| S23–S30 Capability Completion Reports | [docs/s23/](docs/s23/) – [docs/s30/](docs/s30/) |
| S31 Introspection & Reconnaissance | [docs/s31/](docs/s31/) |
| S32 Engineering Hardening Reports | [docs/s32/](docs/s32/) |
| Security Documentation | [docs/sx1.1/](docs/sx1.1/) – [docs/sx1.f/](docs/sx1.f/) |
| Architecture Decisions (ADRs) | [docs/architecture/decisions/](docs/architecture/decisions/) |
| AI Gateway & Routing | [ai/](ai/) |

---

## Contributing

NAV's architecture depends on contract stability. If you are contributing:

- Do not modify frozen sprint contracts (S23–S30, Sx1) without explicit architectural justification and approval.
- Do not couple capabilities that are currently independent.
- Do not hard-code AI providers or models into capability logic — use the AI Gateway.
- Run the full verification suite (`ruff check .`, `mypy .`, `pytest`) before submitting changes.

---

## License

Aryntra NAV is licensed under the Apache License 2.0. See [LICENSE](LICENSE) for the full license text and notice.