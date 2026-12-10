# S-NIM-03: Document 06 — Android Node Architecture

## 1. Architectural Overview (ADR-0030)
The Android NAV Node (`android/`) is a native Kotlin + Jetpack Compose application that acts as an authenticated mobile edge manifestation of NAV. It connects to Private NAV Core over HTTP/HTTPS and Server-Sent Events (SSE) using the exact contracts established in S-NIM-02.

## 2. Package & Module Structure

```text
android/
├── build.gradle.kts
├── settings.gradle.kts
├── gradle.properties
└── app/
    ├── build.gradle.kts
    └── src/
        ├── main/
        │   ├── AndroidManifest.xml
        │   └── java/com/nav/android/
        │       ├── MainActivity.kt
        │       ├── data/
        │       │   ├── Models.kt
        │       │   ├── CredentialStore.kt
        │       │   ├── LocalOutboxStore.kt
        │       │   └── NavApiClient.kt
        │       ├── sync/
        │       │   └── SyncManager.kt
        │       └── ui/
        │           ├── NavViewModel.kt
        │           └── NavMobileApp.kt
        └── test/
            └── java/com/nav/android/
                └── NavAndroidClientTest.kt
```

## 3. Core Responsibilities & Boundaries

* **Identity & Pairing (`CredentialStore`, `NavApiClient.claimPairing`):**
  * Enrolls as `DeviceType.ANDROID` (`"android"`) via `POST /api/v1/devices/pairing/claim`.
  * Stores `device_id` (`dev_and_*`), `token` (`nav_tok_*`), `core_endpoint`, and `execution_mode`.
  * Never logs raw bearer tokens.

* **Conversation & Session Continuity:**
  * Lists and creates sessions via `/api/v1/sessions`.
  * Fetches durable turn history via `GET /api/v1/sessions/{session_id}/messages`.
  * Streams assistant responses via `POST /api/v1/sessions/{session_id}/messages` (`stream: true`).

* **Offline Outbox & Synchronization (`LocalOutboxStore`, `SyncManager`):**
  * When offline, eligible mutations (`append_turn`, `upsert_session`) are queued locally with a deterministic UUIDv4 `operation_id` and marked as `PENDING_SYNC` in the UI (never pretending an unsent turn was accepted by Core).
  * Upon reconnection or foreground resume, `SyncManager.reconcile()` submits the batch to `POST /api/v1/sync/batch`, removes acknowledged `operation_id`s from the outbox, and merges `inbound_deltas`.

* **Revocation & Error Handling:**
  * If Private NAV Core returns `403 Forbidden`, the client transitions to `REVOKED` state, clears active credentials, and prompts the user to re-pair.