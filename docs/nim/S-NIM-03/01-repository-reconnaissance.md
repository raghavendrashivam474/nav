# S-NIM-03: Document 01 — Repository Reconnaissance Report

## 1. Baseline Verification
- **Baseline Release**: `v-nim-02`
- **HEAD Commit**: `9dceba1 chore(release): merge sprint/s-nim-02-hybrid-runtime into main for v-nim-02`
- **Sprint Branch**: `sprint/s-nim-03-device-experience-runtime-integration`
- **Quality Gates Baseline**:
  - `pytest`: 1,150 passed, 1 skipped, 2 deselected, 1 warning (62.76s).
  - `ruff`: 0 violations (`All checks passed!`).
  - `mypy`: 0 errors (Success across 287 source files).
  - Frontend (`ui`): Clean Vite production build (`dist/`).
  - Rust Desktop (`src-tauri`): Clean `cargo check` (`dev` profile).

## 2. API Contract & Endpoint Map (Authoritative)

Reconnaissance verified the actual endpoints mounted in `api/app.py`:

| Endpoint | Method | Auth Required | Request Schema | Response Schema | Purpose |
|---|---|---|---|---|---|
| `/health` | GET | No | None | `dict` | Health status |
| `/api/v1/health` | GET | No | None | `dict` | Health status |
| `/api/v1/devices/pairing/challenge` | POST | Yes (Bearer) | `CreatePairingChallengeRequest` | `PairingChallengeResponse` | Generates 8-char hex single-use pairing code |
| `/api/v1/devices/pairing/claim` | POST | No | `ClaimPairingRequest` | `ClaimPairingResponse` | Claims challenge code, returns device token |
| `/api/v1/devices` | GET | Yes (Bearer) | None | `DeviceListResponse` | Lists user's registered devices |
| `/api/v1/devices/{device_id}/revoke` | POST | Yes (Bearer) | None | `dict` | Revokes device credentials instantly |
| `/api/v1/sessions` | POST | Yes (Bearer) | `CreateSessionRequest` | `SessionResponse` | Creates new conversation session |
| `/api/v1/sessions` | GET | Yes (Bearer) | None | `SessionListResponse` | Lists conversation sessions |
| `/api/v1/sessions/{session_id}` | GET | Yes (Bearer) | None | `SessionResponse` | Retrieves single session detail |
| `/api/v1/sessions/{session_id}` | DELETE | Yes (Bearer) | None | 204 No Content | Deletes session & ledger turns |
| `/api/v1/sessions/{session_id}/messages` | POST | Yes (Bearer) | `MessageRequest` | `MessageResponse` or SSE stream | Submits turn; persists to buffer & ledger |
| `/api/v1/sessions/{session_id}/messages` | GET | Yes (Bearer) | None | `MessageListResponse` | Fetches historical messages from ledger |
| `/api/v1/sync/batch` | POST | Yes (Bearer) | `SyncBatchRequestSchema` | `SyncDeltaPackageSchema` | Reconciles edge outbox & returns server deltas |
| `/api/v1/sync/deltas` | GET | Yes (Bearer) | `since` (query param) | `list[SyncDeltaItemSchema]` | Pulls deltas excluding requesting device |

## 3. Desktop Application State (`ui/` and `src-tauri/`)
- **Tauri v2 IPC (`src-tauri/src/lib.rs`)**:
  - Registered commands: `get_node_status`, `set_device_credentials`, `set_execution_mode`.
  - App state uses in-memory `Mutex<DeviceConfig>`. **Credentials are not persisted to disk.**
- **Frontend UI (`ui/src/`)**:
  - React 19 + TypeScript + Vite + Tailwind CSS.
  - Chat layout, session sidebar, status indicator exist.
  - **Gaps**:
    - No Tauri IPC bridge invoked from TypeScript (`@tauri-apps/api` not yet wired into UI).
    - `api.ts` uses relative URLs (`/api/v1/...`), assuming a local dev proxy. In Tauri desktop mode (`tauri://localhost` or `http://tauri.localhost`), requests require explicit base URL configuration (`http://127.0.0.1:8000`).
    - Dev token in `api.ts` was set to `nav-dev-insecure-token-change-in-prod`, whereas backend expects `nav-dev-secret-token` or paired device token.

## 4. Mobile / Android State
- Inspection confirms **no Android project, Gradle files, Kotlin/Java code, or APK build pipeline exists**.
- S-NIM-02 delivered an architectural blueprint (`09-android-node.md`).
- A clean Android application project must be established in S-NIM-03 following an Architecture Decision Record (ADR).

## 5. Voice State
- Core Python abstractions exist: `SpeechToText`, `TextToSpeech`, `Microphone`, `Speaker`, `VoiceInterface`, `InteractionVoiceAdapter`.
- Backed by optional dependencies (`sounddevice`, `numpy`, `whisper`, `pyttsx3`).
- Verified with unit tests via `FakeMicrophone` and `FakeSpeaker`.
- No HTTP or WebSocket voice ingestion routes exist in `api/app.py`.
