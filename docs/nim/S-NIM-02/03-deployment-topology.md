# S-NIM-02: Deployment Topology & Node Roles

## 1. Overview
Sprint S-NIM-02 establishes a hybrid, multi-device runtime topology enabling NAV to run seamlessly across private server environments, desktop workstations, and mobile Android edge devices while maintaining authoritative state, privacy guarantees, and offline continuity.

```text
+---------------------------------------------------------------------------------+
| Private NAV Core                                                                |
|                                                                                 |
| - Authoritative SQLite Databases (Memory, Context, Device, Ledger, Sync)        |
| - Sx1 Security Plane (SecurityService, Capability Enforcement, Revocation)      |
| - FastAPI Headless Engine (/api/v1/devices, /conversation, /sync, /health)      |
| - Full AI Gateway & Cognitive Execution Subsystem                               |
+---------------------------------------------------------------------------------+
              ▲                                                   ▲
              │ Bearer Token / HTTPS                              │ Bearer Token / HTTPS
              │ Outbox Delta Sync                                 │ Outbox Delta Sync
              ▼                                                   ▼
+-------------------------------------+             +---------------------------------------+
| Desktop NAV Node                    |             | Android NAV Node                      |
| (Tauri v2)                          |             | (Kotlin / JNI)                        |
|                                     |             |                                       |
| - Local Outbox SQLite Store         |             | - Local Outbox SQLite Store           |
| - Adaptive Execution Router         |             | - Adaptive Execution Router           |
| - Local Ollama / Remote Core Proxy  |             | - Local Edge LLM / Remote Core Proxy  |
| - Offline UI / Voice Streaming      |             | - Offline UI / Speech Engine          |
+-------------------------------------+             +---------------------------------------+
```

---

## 2. Node Classifications & Responsibilities

### 2.1 Private NAV Core
- **Authoritative Ledger & Storage**: Stores the complete historical ledger of conversation turns, semantic memory embeddings, and personal context.
- **Central Security Authority**: Generates pairing challenge codes, issues scoped device bearer tokens, and maintains revocation lists.
- **Sync Hub**: Collects client outbox mutations, applies domain conflict policies, and fans out incremental server deltas to registered peer nodes.

### 2.2 Desktop NAV Node (Tauri v2)
- **Local Runtime**: Provides rich multi-window desktop interface with Rust backend bindings.
- **Adaptive Execution**: Evaluates request constraints locally. If marked `LOCAL_ONLY` or Core is offline, executes queries against local Ollama runtime.
- **Local Outbox & Ledger Cache**: Maintains local SQLite database buffering mutations and hydrated session caches.

### 2.3 Android NAV Node
- **Edge Runtime**: Native mobile client optimized for intermittent connectivity and touch/voice interaction.
- **Voice Pipeline**: Streams audio via on-device speech recognition and sentence-chunked synthesis.
- **Resilient Sync Client**: Queues mutations locally while disconnected and pushes outbox batches upon network reconnection.