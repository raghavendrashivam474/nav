# S-NIM-03: Document 02 — Existing Capability Inventory

## 1. Authoritative Backend Core (`runtime/` & `core/`)
| Subsystem | Implementation File | Status | Notes |
|---|---|---|---|
| Composition Root | `runtime/application_container.py` | Operational | Wires Security, Device, Context, Memory, AI Gateway, Ledger, SessionManager, Sync, AdaptiveRouter |
| Device Identity & Pairing | `core/device/service.py`, `core/device/sqlite_device_repo.py` | Operational | SHA-256 token hashing, single-use challenge generation & claiming, instant revocation |
| Conversation Ledger | `core/ledger/sqlite_ledger_repo.py` | Operational | WAL-mode SQLite persistence for sessions & turns; bounded hydration (`limit=20`) |
| Session Management | `runtime/session_manager.py` | Operational | Manages active sessions, bounded `ConversationBuffer`, automatic ledger hydration |
| Synchronization Engine | `core/sync/service.py`, `core/sync/sqlite_sync_repo.py` | Operational | Outbox batch processing, idempotency via `operation_id`, delta retrieval excluding sender |
| Adaptive Router | `core/orchestration/adaptive_router.py` | Operational | 7-stage evaluation enforcing Sx1 security and `LOCAL_ONLY` / `USER_APPROVAL_REQUIRED` invariants |
| Security Boundary | `api/middleware/security.py`, `core/security/service.py` | Operational | Blocks client-injected `_*` keys; enforces Sx1 policy |

## 2. API Layer (`api/`)
- **Authentication (`api/middleware/authentication.py`)**:
  - Validates `Bearer` tokens against `DeviceService.authenticate_token()`.
  - Supports fallback developer token (`NAV_API_TOKEN`, default `nav-dev-secret-token`).
  - Rejects missing tokens with `401` and invalid/revoked tokens with `403`.
- **Routes**:
  - `api/routes/devices.py`: Challenge creation, challenge claim, device listing, device revocation.
  - `api/routes/sessions.py`: Create, list, get, delete sessions.
  - `api/routes/conversation.py`: Synchronous & SSE streaming turn execution + ledger persistence.
  - `api/routes/sync.py`: Outbox batch reconciliation and incremental delta pull.

## 3. Desktop Node (`ui/` & `src-tauri/`)
- **Native Shell (`src-tauri/src/lib.rs`)**:
  - Tauri v2 application with `get_node_status`, `set_device_credentials`, and `set_execution_mode`.
- **Frontend (`ui/src/`)**:
  - React 19 + TypeScript + Tailwind CSS v4.
  - Components: `App.tsx`, `ChatArea.tsx`, `SessionSidebar.tsx`, `StatusIndicator.tsx`.

## 4. Voice Subsystem (`interfaces/voice/`)
- **Contracts & Orchestration**: `VoiceInterface` (S4) and `InteractionVoiceAdapter` (S19).
- **Audio Hardware**: `Microphone` and `Speaker` (using optional `sounddevice` + `numpy`).
- **Providers**: Whisper STT (`whisper_stt.py`), Pyttsx3 TTS (`pyttsx3_tts.py`), and deterministic mocks (`mock_stt.py`, `mock_tts.py`).

## 5. Preservation Boundaries (Must Not Be Modified Casually)
- `ApplicationContainer` composition structure.
- `Orchestrator`, `InteractionLayer`, `SecurityService` (Sx1), `AdaptiveExecutionRouter`.
- `SQLiteLedgerRepository`, `DeviceService`, `SyncService` contracts.
