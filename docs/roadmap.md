# NAV Development Roadmap

This document outlines the development trajectory of NAV (*Navigate · Augment · Venture*), tracking completed capability milestones, active hardening sprints, and future architectural horizons.

---

## Phase 1: Core Foundation & Early Capabilities (v0.1 – v0.10) — Complete / Historical
- [x] **S1: Core Skeleton & Contracts** (`v0.1`) — Base interfaces, Orchestrator, CapabilityRegistry.
- [x] **S2: Quality & Tooling** (`v0.2`) — Ruff, Mypy, logging infrastructure, test harness.
- [x] **S3: AI Gateway & Cognition** (`v0.3`) — Pluggable Ollama/OpenAI reasoning abstraction.
- [x] **S4: Voice Pipeline** (`v0.4`) — Local Whisper STT and pyttsx3 TTS boundary.
- [x] **S5: Model Router** (`v0.5`) — Cost, quality, and privacy-aware dynamic model routing.
- [x] **S6: Persistent Memory** (`v0.6`) — SQLite-backed cross-session memory with clean storage abstraction.
- [x] **S7: Research Capability** (`v0.7`) — Web discovery, search abstraction, bounded retrieval, and claim synthesis.
- [x] **S8: Context Optimization & Integration** (`v0.8`) — Unified memory + research context builder.
- [x] **S9: Real-World Testing & Usability** (`v0.9`) — End-to-end capability validation and CLI usability.
- [x] **S10: Research Continuity & Search Cache** (`v0.10`) — Multi-provider fallback and clean topic switching.

---

## Phase 2: Runtime, Environment & Interaction Plane (v1.1 – v1.12) — Complete / Reference
- [x] **S11: NAV v1 Foundation & Context Manager** (`v1.1`) — Context manager contract and external integration model.
- [x] **S12: Personal Context Model** (`v1.2`) — User profile, personal context representation, ADR-0006.
- [x] **S13: Memory Intelligence** (`v1.3`) — Semantic indexing and memory retrieval scoring.
- [x] **S14: Memory → Context Integration** (`v1.4`) — Dynamic context injection from persistent stores.
- [x] **S15: Persistent Research Investigations** (`v1.5`) — Structured investigation persistence in SQLite.
- [x] **S16: Investigation Continuity** (`v1.6`) — Multi-session investigation resumption and history.
- [x] **S17: Technical Intelligence & Workflows** (`v1.7`) — Work execution and technical agentic flows.
- [x] **S18: Human-in-the-Loop & Active Work Control** (`v1.8`) — User intervention, approval checkpoints, and task suspension.
- [x] **S19: Interaction & Presence Model** (`v1.9`) — Terminal presence renderer and session lifecycle boundary.
- [x] **S20: Identity & Security Plane** (`v1.10`) — Security plane foundation and identity descriptors.
- [x] **S21: Multi-Device Foundation** (`v1.11`) — Device identity, state origin, and cross-device descriptors.
- [x] **S22: Integration & Real-World Validation** (`v1.12`) — End-to-end multi-device and runtime integration validation.

---

## Security Plane: Sx1 Blackbox Campaign (vx1.1 – vx1.f) — Complete / Frozen
- [x] **Sx1.1: Identity & Authority** (`vx1.1`) — Cryptographic actor identities, role verification, and policy assertions.
- [x] **Sx1.2: Capability & Execution Boundary Hardening** (`vx1.2`) — Strict sandboxing and boundary validation.
- [x] **Sx1.3: Identity Provenance & Authentication Hardening** (`vx1.3`) — Tamper-evident message tracing and credential verification.
- [x] **Sx1.4: Service & Execution Boundary Hardening** (`vx1.4`) — Rate limits, session scoping, and privilege separation.
- [x] **Sx1.F: Aggregate Cross-Boundary Security Campaign** (`vx1.f`) — Comprehensive adversarial test suite and attack verification.

---

## Phase 3: Cognitive Capabilities Sequence (v2.0 – v2.7) — Complete / Frozen
- [x] **S23: External Information (Acquire)** (`v2.0`) — Structured discovery, bounded retrieval, untrusted-data wrapping.
- [x] **S24: Evidence Layer (Represent)** (`v2.1`) — Structured claims, confidence scoring, provenance tracking.
- [x] **S25: Evidence Synthesis (Synthesize)** (`v2.2`) — Multi-source synthesis, conflict resolution, reasoned findings.
- [x] **S26: Comparison Engine (Compare)** (`v2.3`) — Pairwise and structural difference evaluation across entities.
- [x] **S27: Reasoning Engine (Reason)** (`v2.4`) — Deductive and inductive propositional reasoning with validity checks.
- [x] **S28: Decision Engine (Decide)** (`v2.5`) — Multi-criteria decision analysis, trade-off evaluation, and fallback handling.
- [x] **S29: Action Engine (Act)** (`v2.6`) — Authorized, policy-checked, sandboxed external action execution.
- [x] **S30: Observation Engine (Observe)** (`v2.7`) — Post-execution state verification and outcome observation.

---

## Phase 4: Introspection, Hardening & Stabilization (v2.8+) — Active
- [x] **S31: Project Introspection & Reconnaissance** (`v2.8`) — Full repository audit, technical debt register, architecture reconstruction.
- [ ] **S32: Engineering Hardening & Baseline Stabilization** (Active) — Production typing hardening, test hygiene (0 Mypy errors), Ruff compliance (0 errors), documentation reconciliation, cognitive integration contract proposal.

---

## Future Horizons & Backlog (Non-Preempted)

> **Note on Roadmap Governance:** As established in the S31 reconciliation report (`docs/s31/documentation-and-roadmap-reconciliation.md`), future sprint boundaries are not permanently locked until researched and approved via Architecture Decision Records.

1. **Cognitive Integration Loop (S33+ Candidate):**
   - End-to-end integration contracts connecting Decision (S28) $\rightarrow$ Action (S29) $\rightarrow$ Observation (S30) $\rightarrow$ Reasoning (S27).
   - Autonomous iteration governed by fail-closed security policies and human approval gates.
2. **Continuity & Memory Bridge:**
   - Observation $\rightarrow$ Long-term memory integration.
   - Cross-session cognitive state continuity.
3. **Sx2 Security Tracks (S2-R01 – S2-R10):**
   - Encrypted data vaults, granular cryptographic audit logging, capability-level resource quotas.
4. **Planning & Dynamic Specialization:**
   - Goal decomposition, multi-step plan generation, and runtime capability specialization.
