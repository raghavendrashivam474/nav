# ADR-0030 — Android Native Client Architecture

## Status
Accepted

## Context
S-NIM-02 established the backend contracts for multi-device registration (`DeviceType.ANDROID`), pairing challenges (`/api/v1/devices/pairing/challenge` and `/claim`), durable conversation ledger (`/api/v1/sessions` and `/messages`), and outbox delta synchronization (`/api/v1/sync/batch` and `/deltas`). However, reconnaissance in S-NIM-03 confirmed that no Android project or mobile client code existed in the repository beyond the `09-android-node.md` architectural blueprint.

S-NIM-03 requires a genuine, installable Android NAV Node capable of secure device pairing, independent authentication, persistent local outbox queuing, offline-to-online synchronization, and cross-device conversation continuity.

## Existing Architecture
- **Private NAV Core**: FastAPI + SQLite authoritative backend (`api/`, `core/`, `runtime/`).
- **Desktop NAV Node**: Tauri v2 (`src-tauri/`) + React 19 / TypeScript (`ui/`).
- **Android Blueprint (`docs/nim/S-NIM-02/09-android-node.md`)**: Referenced local SQLite/Room persistence, WorkManager background sync on network recovery, and pairing via challenge codes.

## Problem
We must select an Android client architecture that produces a genuine Android APK, integrates cleanly with NAV Core's REST + SSE contracts, supports Android lifecycle and network constraints, protects credentials, and avoids duplicating core backend logic.

## Options Considered

### Option A: Native Android (Kotlin + Jetpack Compose + SQLite Outbox + Coroutines)
- **Pros**: First-class Android lifecycle integration, native `EncryptedSharedPreferences` / Keystore credential protection, native SQLite/Room outbox persistence, clean `WorkManager` / `ConnectivityManager` integration, zero bridge overhead for microphone/audio permissions, standard Gradle APK build pipeline.
- **Cons**: Separate UI codebase from Desktop React UI.

### Option B: Tauri v2 Mobile Wrapper around `ui/`
- **Pros**: Reuses React components from `ui/`.
- **Cons**: Tauri mobile requires complex NDK/Rust cross-compilation toolchains; `src-tauri` desktop windowing and filesystem config paths are desktop-specific; background synchronization and native Android lifecycle handling inside a WebView are fragile.

### Option C: React Native / Flutter Cross-Platform Rewrite
- **Pros**: Cross-platform mobile framework.
- **Cons**: Introduces a heavy third-party framework and large dependency tree not currently used in NAV, violating the minimal-dependency and preservation principles.

## Decision
We select **Option A: Native Android (Kotlin + Jetpack Compose + Coroutines + SQLite Outbox)** located under `android/`.

Key architectural components:
1. **`NavApiClient`**: Native HTTP + SSE streaming client speaking directly to `/api/v1/devices/*`, `/api/v1/sessions/*`, and `/api/v1/sync/*` with Bearer authentication.
2. **`CredentialStore`**: Persists `device_id`, `device_token`, `core_endpoint`, and `execution_mode` in Android private storage (`EncryptedSharedPreferences` with fallback for JVM unit tests) without exposing raw tokens in UI logs.
3. **`LocalOutboxStore`**: Local SQLite persistence for pending `OutboxOperation` records (`operation_id` UUIDv4, `entity_type`, `operation_type`, `payload`, `created_at`, `base_revision`) and cached session/turn headers.
4. **`SyncManager` / `ConnectivityObserver`**: Observes network state transitions and flushes pending outbox mutations via `POST /api/v1/sync/batch`, recording server acknowledgements and applying inbound deltas.
5. **UI Layer (`MainActivity`, `NavMobileApp`)**: Jetpack Compose screens for Pairing, Conversation (with streaming display and offline pending indicators), Session Drawer, and Node Settings.

## Consequences
- **Benefits**: Matches the S-NIM-02 Android blueprint (`09-android-node.md`), respects Android lifecycle and battery constraints (no always-running foreground service), and maintains a strict client-server boundary where Private NAV Core remains the single authoritative ledger.
- **Trade-offs**: Kotlin UI components are maintained alongside the React desktop UI, mitigated by keeping all business rules, routing, and conflict resolution strictly on Private NAV Core.

## Security and Privacy Impact
- Device identity is never self-assigned; Android claims a single-use challenge code to receive a server-issued `dev_and_*` ID and `nav_tok_*` secret.
- `401`/`403` responses immediately mark the local node as unauthenticated/revoked and halt background synchronization.
- `LOCAL_ONLY` and `RESTRICTED` privacy levels are respected.

## Migration Strategy
- Additive creation of `android/` project directory. No breaking changes to `api/`, `core/`, `runtime/`, `ui/`, or `src-tauri/`.

## Testing Strategy
- JVM unit and integration tests for `NavApiClient`, `LocalOutboxStore`, `SyncManager`, and pairing/revocation state transitions.
- End-to-end cross-device continuity tests verifying Desktop <-> Android session and turn synchronization against Private NAV Core.
