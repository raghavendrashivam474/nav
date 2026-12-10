# S-NIM-03: Cross-Device Continuity Matrix

## 1. Overview
Sprint S-NIM-03 establishes unified conversation continuity across heterogeneous NAV nodes. This matrix maps the interaction patterns, state convergence paths, and verification artifacts validated across Desktop and Android form factors.

---

## 2. Cross-Device Continuity Matrix

| Scenario ID | Primary Device | Secondary Device | Continuity Path | Convergence Mechanism | Verification Test | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **CONT-01** | Desktop Workstation | Android Handheld | Desktop originates session & prompts -> Android joins active session | Shared `session_id`, ledger fetch via `GET /api/v1/sessions/{id}/messages` | `tests/test_s_nim_03_continuity.py::test_scenario_a_desktop_to_android_continuity` | **PASSED** |
| **CONT-02** | Android Handheld | Desktop Workstation | Android sends prompt -> Desktop observes reply & continues stream | Real-time SSE / REST poll, chronological sort by `created_at` | `tests/test_s_nim_03_continuity.py::test_scenario_b_android_to_desktop_continuity` | **PASSED** |
| **CONT-03** | Android Handheld (Offline) | NAV Core (Online) | Android queues turns in local outbox -> Reconnects -> Flushes batch | `POST /api/v1/sync/batch` idempotent append into `ledger_turns` | `tests/test_s_nim_03_continuity.py::test_offline_android_queue_and_batch_sync` | **PASSED** |
| **CONT-04** | Desktop Node | Android Node | Concurrent turns sent within overlapping timeframes | NAV Core timestamps `created_at` server-side; sequence is deterministic | `tests/test_s_nim_03_continuity.py::test_concurrent_multi_device_turn_submission` | **PASSED** |
| **CONT-05** | Any Paired Node | NAV Core | Query turn history with provenance attribution | Server response includes `device_id` and assistant provenance | `tests/test_s_nim_03_continuity.py::test_session_turn_provenance_integrity` | **PASSED** |

---

## 3. Architecture Convergence Summary
- **Server as Source of Truth**: Neither Desktop nor Android client maintains conflicting authoritative session states. Both read from and write to NAV Core's unified `SessionManager` and `SQLiteLedgerRepository`.
- **Client Cache Synchronization**: Clients refresh local buffers after sending messages or receiving delta payloads (`GET /api/v1/sync/deltas`).
- **Attribution Contract**: Every turn exposed to clients via `/api/v1/sessions/{id}/messages` contains `device_id: str | None`, enabling UIs to display which physical node issued each message.
