# S-NIM-02: Target Architecture & System Design

## 1. System Vision & Node Topology
NAV is a unified personal intelligence system. Multiple devices (Laptop Desktop Node, Phone Android Node) connect securely to a Private NAV Core, sharing one authoritative identity, persistent context, and memory while maintaining complete local-first offline autonomy.

```text
                 ┌──────────────────────────────────────────────┐
                 │               PRIVATE NAV CORE               │
                 │  - FastAPI Application Container             │
                 │  - Sx1 Security Plane & Device Registry      │
                 │  - Authoritative SQLite Memory & Context     │
                 │  - Persistent Conversation Ledger            │
                 │  - Synchronization Ingestion Engine          │
                 │  - Central AI Gateway Providers              │
                 └──────────────────────┬───────────────────────┘
                                        │
                      Authenticated TLS / WireGuard
                                        │
             ┌──────────────────────────┴──────────────────────────┐
             │                                                     │
             ▼                                                     ▼
┌─────────────────────────┐                           ┌──────────────────────────┐
│    DESKTOP NAV NODE     │                           │     ANDROID NAV NODE     │
│  (Tauri v2 + Rust Core) │                           │     (Native APK/Kotlin)  │
│ - Encrypted Local DB    │                           │ - Encrypted SQLite (SQLCipher)
│ - Local Outbox Engine   │                           │ - Local Outbox Engine    │
│ - Local Execution Engine│                           │ - Local Turn Ledger      │
│ - Adaptive Router       │                           │ - Native Audio & Sync    │
│ - Bounded Buffer        │                           │ - Bounded Buffer         │
└─────────────────────────┘                           └──────────────────────────┘
```

---

## 2. Component Responsibility Matrix

| Subsystem | Private NAV Core | Desktop NAV Node | Android NAV Node |
| :--- | :--- | :--- | :--- |
| **Identity & Security** | Authoritative Device Registry, Token Authority, Sx1 Plane | Local Device Credential Store, Sx1 Local Policy | Local Device Credential Store, Sx1 Local Policy |
| **Persistence** | Canonical Memory DB, Canonical Context DB, Global Turn Ledger | Encrypted Local Turn DB, Context Replica, Sync Outbox | Encrypted Local Turn DB, Context Replica, Sync Outbox |
| **Execution** | Central High-Capacity AI Providers, Complex Synthesis | Local AI Provider (Ollama/ONNX), Central Proxy | Lightweight Local Provider, Central Proxy |
| **Sync Engine** | Ingestion Coordinator, Conflict Resolver, Tombstone Arbiter | Client Outbox Producer, Inbound Delta Consumer | Client Outbox Producer, Inbound Delta Consumer |
| **Voice Processing** | Voice Streaming WebSocket Protocol | Desktop Audio Ingest, Local STT/TTS Fallback | Native Android Audio Record/Playback |

---

## 3. Adaptive Execution Routing Engine

### 3.1 Routing Decision Order (Non-Negotiable)
Every execution request is evaluated in strict sequential order:
1. **Security Authorization (Sx1)**: Verify calling actor, device permissions, and capability constraints. Fails closed.
2. **Privacy Classification**:
   - `LOCAL_ONLY`: Must execute on the originating device; never transmits data over network.
   - `PRIVATE_CORE_ALLOWED`: Remote execution on private NAV Core is permitted.
   - `USER_APPROVAL_REQUIRED`: Requires explicit human prompt before transmission.
   - `ONLINE_REQUIRED`: Requires connectivity; if offline, return structured limitation.
3. **Capability Availability**: Determine if the requested capability is registered and operational on the target node.
4. **Connectivity State**: Check network reachability to Private Core.
5. **Resource Capacity**: Verify available CPU, RAM, battery, thermal thresholds.
6. **Execution Quality & Model Fit**: Match model size/quantization to task complexity.
7. **Latency & Efficiency**: Prefer local execution when latency is critical and capability is equivalent.

### 3.2 Target Execution Targets
- `LOCAL_DESKTOP`: Local inference on laptop.
- `LOCAL_ANDROID`: Local lightweight inference on Android device.
- `PRIVATE_CORE`: Private server execution.
- `UNAVAILABLE`: Structured fallback explanation when constraints cannot be satisfied.

---

## 4. Persistent Conversation Ledger & Session Hydration

```text
                [User Message / SSE Stream]
                             │
                             ▼
             ┌───────────────────────────────┐
             │ Persistent Ledger Store       │ ◄── Write turn immediately (Idempotent UUID)
             │ (SQLite conversations & turns)│
             └───────────────┬───────────────┘
                             │
                             ▼
             ┌───────────────────────────────┐
             │ ConversationBuffer            │ ◄── Sliding window token budget pruning
             │ (In-Memory Bounded)           │
             └───────────────┬───────────────┘
                             │
                             ▼
             ┌───────────────────────────────┐
             │ CognitionCapability           │ ◄── Assembles prompt from bounded turns + context
             └───────────────────────────────┘
```

---

## 5. Device Synchronization Engine (Outbox Pattern)
- Every offline mutation generates an `OutboxOperation(operation_id, device_id, entity_type, entity_id, operation_type, payload, base_revision, created_at)`.
- Upon network reconnection:
  1. Node authenticates via per-device cryptographic token.
  2. Node transmits pending outbox batch.
  3. Private Core applies idempotent deduplication against `processed_operations` log.
  4. Private Core executes domain conflict policy (append-only for turns, versioned tombstones for deletions, conflict records for simultaneous edits).
  5. Private Core returns sync acknowledgement with server delta package.
  6. Node marks outbox operations as acknowledged and purges committed entries.