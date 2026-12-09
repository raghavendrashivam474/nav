# S-NIM-02: Hybrid Runtime, Adaptive Intelligence & Device Continuity Foundation

## Sprint Metadata
- **Sprint**: S-NIM-02
- **Baseline Release**: v-nim-01 (`ab27ecb`)
- **Target Release**: v-nim-02
- **Branch**: `sprint/s-nim-02-hybrid-runtime`
- **Architectural North Star**: *One intelligence. Multiple environments. Persistent continuity. User-controlled execution.*

## Sprint Documents Index
1. `01-current-state-reconciliation.md` — Complete architectural audit answering all 11 core questions & senior handover concerns.
2. `02-target-architecture.md` — Target hybrid runtime topology, data ownership, trust boundaries, and execution models.
3. `03-deployment-topology.md` — Private core, desktop node, and Android node runtime topologies.
4. `04-device-identity-and-security.md` — Cryptographic device pairing, token lifecycle, and Sx1 revocation enforcement.
5. `05-adaptive-execution.md` — Privacy-hardened execution routing and local/remote execution provider abstractions.
6. `06-persistent-conversation-ledger.md` — Durable turn storage, schema migrations, and session restoration design.
7. `07-synchronization-design.md` — Outbox pattern, idempotent delta sync, tombstones, and conflict policies.
8. `08-desktop-node.md` — Tauri v2 desktop local runtime and encrypted storage.
9. `09-android-node.md` — Native Android client, pairing lifecycle, and offline continuity.
10. `10-voice-integration.md` — Streaming voice protocol preserving ADR-0025 with local STT/TTS.
11. `11-test-and-verification-plan.md` — Quality gates and multi-device adversarial validation plan.
12. `12-implementation-handover.md` — Final engineering handover report.
13. `13-known-limitations.md` — Explicit limitation log.

## Architectural Decision Records (S-NIM-02)
- `ADR-0026`: Hybrid Multi-Device Topology & Node Identity
- `ADR-0027`: Persistent Conversation Ledger & Session Hydration
- `ADR-0028`: Privacy-Constrained Adaptive Execution Routing
- `ADR-0029`: Outbox-Based Delta Synchronization & Conflict Resolution Policy
