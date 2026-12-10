# S-NIM-03: Cross-Device Conversation Continuity Report

## 1. Executive Summary

Cross-device conversation continuity ensures that a user interacting with NAV across multiple devices (Desktop workstation, laptop, Android smartphone, tablet) experiences a unified, consistent, and causally coherent dialogue.

In accordance with [ADR-0027: Durable SQLite Ledger](../../architecture/decisions/0027-durable-sqlite-ledger.md) and [ADR-0029: Outbox Delta Synchronization and Conflict Resolution](../../architecture/decisions/0029-outbox-delta-sync-conflict-resolution.md), conversation continuity is built upon two core principles:
1. **Authoritative Ledger Sovereignty**: The Private Core SQLite ledger (`ledger_sessions` and `ledger_turns`) is the single source of truth for conversation state. Edge devices never maintain competing forks or negotiate decentralized consensus.
2. **Device-Attributed Provenance**: Every turn recorded in the ledger preserves the originating `device_id`, distinguishing user utterances across devices and assistant responses (`nav_core`).

---

## 2. Tested Continuity Scenarios

Automated integration tests in `tests/test_s_nim_03_continuity.py` verify all continuity scenarios against live application containers and HTTP endpoints:

### Scenario A: Desktop to Android Continuity
- **Action**: Desktop workstation pairs via challenge code, creates a conversation session, and submits a message turn.
- **Verification**: Android node queries `GET /api/v1/sessions/{session_id}` and `GET /api/v1/sessions/{session_id}/messages`.
- **Result**: Android receives full session metadata, user utterance with `device_id="dev_des_..."`, and assistant response with `device_id="nav_core"`.

### Scenario B: Android to Desktop Continuity
- **Action**: Paired Android node creates a session on the go and posts a message.
- **Verification**: Desktop client loads the session.
- **Result**: Desktop renders all turns with Android device provenance and chronologically accurate timestamps.

### Scenario C: Offline Operation & Idempotent Sync Reconciliation
- **Action**: Android node records offline turns in its `LocalOutboxStore`. Upon reconnection, it batches the mutations and posts to `POST /api/v1/sync/batch`.
- **Verification**: Core sync service processes `APPEND_TURN`, updates the authoritative SQLite ledger, and acknowledges the operation ID.
- **Idempotency**: Repeated submission of the identical batch acknowledges operations without creating duplicate turns or violating foreign key constraints.

### Scenario D: Cryptographic Revocation Isolation
- **Action**: Desktop node revokes Android node credentials via `POST /api/v1/devices/{device_id}/revoke`.
- **Verification**: Android node is immediately denied further turns (`HTTP 403 Forbidden`) and rejected by the sync engine.
- **Result**: Unrevoked Desktop node continues uninterrupted without session contamination.

### Scenario E: Interleaved Multi-Device Conversation Ordering
- **Action**: Turn 1 submitted from Desktop, Turn 2 from Android, Turn 3 from Desktop in the same session.
- **Verification**: Both devices fetch messages.
- **Result**: All 6 turns (3 user + 3 assistant) match causal ordering across both views, with exact originating `device_id` per turn.

---

## 3. Freshness and Reconciliation Mechanics

1. **Active Real-Time Interaction**:
   - Desktop and Android clients stream AI replies in real time using HTTP SSE (`/api/v1/sessions/{session_id}/messages` with `stream=true`).
2. **Foreground Hydration**:
   - On application launch or foreground (`onResume` on Android, window focus on Desktop), the client fetches `GET /api/v1/sessions` and current turns.
3. **Delta Polling**:
   - Clients poll `GET /api/v1/sync/deltas?since={timestamp}` or reconcile outbox mutations via `POST /api/v1/sync/batch`.
   - Local turns pending sync carry `isPendingSync: true` and are cleared only when confirmed by server `acknowledged_ids`.

---

## 4. Test Execution Summary

```text
tests/test_s_nim_03_continuity.py::test_scenario_a_desktop_to_android_continuity PASSED
tests/test_s_nim_03_continuity.py::test_scenario_b_android_to_desktop_continuity PASSED
tests/test_s_nim_03_continuity.py::test_scenario_c_offline_outbox_reconciliation_and_idempotency PASSED
tests/test_s_nim_03_continuity.py::test_scenario_d_revocation_isolation PASSED
tests/test_s_nim_03_continuity.py::test_scenario_e_interleaved_multi_device_conversation PASSED
```