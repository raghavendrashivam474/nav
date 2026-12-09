# Known Limitations & Deferred Work (NAV-S32)

## 1. Executive Summary

This document records the verified engineering boundaries, intentional design constraints, and deferred roadmap items in NAV v2.8 following the completion of Sprint NAV-S32.

---

## 2. Capability & Architectural Limitations

### 2.1 Autonomous Cognitive Loop Execution (Deferred to S33+)
- **Current State:** S28 (Decide), S29 (Act), S30 (Observe), and S27 (Reason) operate as discrete, independently invokable capabilities with explicit contracts.
- **Limitation:** An autonomous, cyclic execution orchestrator that automatically chains `Decide → Act → Observe → Reason` without external caller orchestration is **not implemented** in v2.8.
- **Status:** Formally specified in `docs/s32/cognitive-integration-contract-proposal.md`; execution implementation is slated for Sprint S33+.

### 2.2 Security Plane Scope (Sx1 Complete, Sx2 Deferred)
- **Current State:** Sx1 Blackbox security architecture is complete and frozen (`vx1.f`), providing cryptographic actor identities, role verification, execution sandboxing, and fail-closed policy authorizers.
- **Limitation:** Advanced security tracks defined under Sx2 (encrypted at-rest data vaults, capability-level hardware quotas, cryptographic tamper-evident audit logs) are part of the future roadmap and are **not yet implemented**.

### 2.3 Persistence Architecture
- **Current State:** Storage is managed via discrete, storage-agnostic SQLite repositories (`nav_memory.db`, `nav_work.db`, `nav_investigations.db`) and in-memory session caches.
- **Limitation:** No unified cross-capability graph store, vector database, or distributed database layer is present. In-memory evidence and decisions are session-scoped unless explicitly persisted to memory or work stores.

### 2.4 Voice & Hardware Interfaces
- **Current State:** Voice pipeline (Whisper STT / pyttsx3 TTS) is isolated as an interface modality behind the orchestrator boundary.
- **Limitation:** Live voice tests requiring physical audio input/output devices are automatically skipped in headless CI and automated test environments (`2 skipped` tests in test suite).

### 2.5 External Web Retrieval Dependencies
- **Current State:** External information acquisition (S23) uses DuckDuckGo discovery and HTTPX retrieval with strict `<untrusted_source_data>` isolation.
- **Limitation:** External retrieval is subject to third-party availability, network latency, and provider rate-limiting. Offline and isolated execution relies on configured mock providers.
