# S-NIM-03: Document 04 — Implementation Plan

## Phase 0 — Reconnaissance & Baseline Protection (Completed)
- Verified `v-nim-02` (`9dceba1`) baseline and all quality gates (1,150 pytest, ruff, mypy, vite, cargo).
- Documented existing API contracts, capabilities, and gaps in `01`–`04`.

## Phase 1 — Desktop NAV Node Completion (EPIC 1)
1. **Native Persistence & IPC (`src-tauri/src/lib.rs`)**:
   - Extend `AppState` to load/save `DeviceConfig` to an application config file on disk so credentials survive restarts.
   - Add IPC commands for pairing claim, authenticated API configuration retrieval, and clearing/revoking credentials without leaking raw tokens into general UI display.
2. **Frontend API & Continuity (`ui/src/`)**:
   - Fix schema alignment (`turns_count`, `status`, `last_activity_at`).
   - Support dynamic `coreEndpoint` and authenticated Bearer token headers.
   - Add Device Pairing & Node Status panel (challenge generation, claim flow, execution mode selection).
   - Add offline outbox queue & synchronization button/auto-reconciliation (`POST /api/v1/sync/batch`, `GET /api/v1/sync/deltas`).
   - Handle `401`/`403` revoked device state gracefully.

## Phase 2 — Android Architecture & Project Foundation (EPIC 2)
1. **ADR-0030**: Document the selection of native Android (Kotlin + Jetpack Compose + Coroutines + Room/SQLite outbox + OkHttp/Retrofit-style HTTP client) in `docs/architecture/decisions/0030-android-native-client-architecture.md`.
2. **Android Project (`android/`)**:
   - Create Gradle project structure (`android/app/src/main/...`) with Kotlin source for:
     - Secure credential storage (`CredentialStore`).
     - Pairing & authentication workflow (`NavApiClient`, `PairingScreen`).
     - Conversation & SSE streaming (`ConversationScreen`, `ChatViewModel`).
     - Local SQLite/Room-compatible outbox persistence (`LocalOutboxStore`) & background/reconnect sync (`SyncWorker`).
   - Include unit/integration test suite and verification script.

## Phase 3 — Cross-Device Conversation Continuity & Sync (EPIC 3)
1. Verify session creation, turn attribution (`device_id`), bounded hydration, and outbox sync across Desktop and Android principals.
2. Add comprehensive backend/multi-client integration tests (`tests/test_s_nim_03_continuity.py`) covering Scenarios A, B, C, and D.

## Phase 4 — Voice Integration Vertical Slice (EPIC 4)
1. Expose `/api/v1/voice/transcribe` and `/api/v1/voice/speak` (or `/api/v1/sessions/{session_id}/voice`) backed by `ApplicationContainer` and `interfaces/voice/`.
2. Connect Desktop UI push-to-talk voice control to the voice vertical slice.

## Phase 5 — Security, Reliability, Observability & Final Verification (EPIC 5)
1. Verify device isolation, anti-spoofing, revocation, and privacy enforcement (`LOCAL_ONLY`, `USER_APPROVAL_REQUIRED`).
2. Complete all S-NIM-03 documentation (`05` through `14`) and verify all quality gates pass.
