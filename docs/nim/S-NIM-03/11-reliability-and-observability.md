# S-NIM-03: Reliability and Observability Report

## 1. Executive Summary
This report evaluates the resilience, error-handling capabilities, and telemetry instrumentation across NAV Core and edge nodes (Desktop and Android) during S-NIM-03.

---

## 2. Reliability Mechanisms

### 2.1 Offline Queuing and Synchronization (Android Node)
- **Local Outbox**: Native Android node uses `LocalOutboxStore` backed by `Room` (`sqlite`) to buffer outgoing messages when network connectivity to NAV Core is unavailable.
- **Sync Convergence**: `SyncManager` executes atomic batch synchronization via `POST /api/v1/sync/batch` upon reconnection:
  - If a turn cannot be submitted immediately, it transitions through states: `PENDING -> SYNCED` (or `FAILED` after max retry exhaustion).
  - Server-side deduplication relies on unique `turn_id` keys in `SQLiteLedgerRepository`, guaranteeing idempotent insertion.
- **Deltas Fetching**: Incremental delta synchronization via `GET /api/v1/sync/deltas?since={timestamp}&device_id={device_id}` enables efficient background catch-up without refetching complete conversation buffers.

### 2.2 Connection Resiliency (Desktop Client)
- **Automatic Health Probing**: Desktop node polls `/health` periodically (configurable 10s default), maintaining real-time connectivity status badges in the UI header (`Online`, `Connecting`, `Offline`).
- **SSE Stream Auto-Reconnection & Graceful Fallback**:
  - SSE turn streaming in `api.ts` parses incoming server-sent events chunk-by-chunk.
  - If streaming fails or disconnects mid-flight, fallback endpoints fetch the latest state from `/api/v1/sessions/{session_id}/messages`.
  - Non-streaming mode is supported seamlessly by setting `stream: false`.

### 2.3 Audio Hardware & Provider Fallbacks (Voice Subsystem)
- **Hermetic Fallbacks**: When Whisper model checkpoints or hardware neural accelerators are unconfigured in headless testing environments, mock fallbacks provide predictable deterministic transcriptions and silent WAV synthesis.
- **Microphone Access Recovery**: Desktop `ChatArea.tsx` catches microphone permission denials or device-busy exceptions, notifying the operator while leaving the text input stream functional.

---

## 3. Observability & Telemetry

### 3.1 Structured Logging
All backend endpoints and background workers log via Python's standard `logging` configured with structured timestamps, subsystem names, and severity levels:
- `core.device.service`: Pairing challenge generation, node enrollment, token touched timestamps, and revocation events.
- `api.routes.conversation`: Session creation, SSE stream lifecycles, and message append operations.
- `capabilities.sync.sync_service`: Batch delta processing counts, idempotency hits, and conflict resolution logs.
- `interfaces.voice`: STT audio decoding duration, transcription word counts, and TTS audio synthesis latencies.

### 3.2 Provenance Auditing
Every ledger turn records:
- `device_id`: Cryptographic identifier of the initiating hardware client (e.g. `dev_des_...` or `dev_and_...`).
- `created_at`: UTC ISO-8601 server-anchored timestamp.
- `token_count`: Prompt and completion token consumption for local capacity tracking.
