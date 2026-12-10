# S-NIM-03: Android NAV Node Implementation Report

## 1. Executive Summary

In accordance with [ADR-0030: Android Client Architecture and Runtime Model](../../architecture/decisions/0030-android-client-architecture.md), a native Android client has been implemented in Kotlin and Jetpack Compose under the `android/` directory.

The Android node acts as a first-class participant in the NAV ecosystem:
- **Pairing**: Exchanges 8-character pairing codes with Private Core via `POST /api/v1/devices/pairing/claim`.
- **Authentication**: Passes device-specific Bearer tokens with every request.
- **Ledger-Authoritative Sync**: Interacts with `POST /api/v1/sync/batch` and `GET /api/v1/sync/deltas`.
- **Local Outbox**: Caches offline turns in an in-memory & file-backed store and drains idempotently upon reconnect or app foreground.
- **No Background Services**: Uses foreground lifecycle (`onResume`) and Android `ConnectivityManager` callbacks for lightweight reconnect sync without battery drain or wake locks.
- **Verified Build**: Successfully assembled installable APK (`android/app/build/outputs/apk/debug/app-debug.apk`, 16.18 MB) with all JVM unit tests passing.

---

## 2. Directory & Component Architecture

```text
android/
├── build.gradle.kts # Root Gradle build configuration (Kotlin 1.9.24, AGP 8.5.0)
├── settings.gradle.kts # Project settings and repository configuration
├── gradle.properties # JVM heap (2048MB) and Java 21 path
├── gradlew.bat / gradlew # Gradle 8.7 wrapper
├── app/
│ ├── build.gradle.kts # App build config (Compose BOM, OkHttp, Coroutines)
│ ├── proguard-rules.pro # R8/Proguard rules
│ └── src/
│ ├── main/
│ │ ├── AndroidManifest.xml # Permissions (INTERNET, ACCESS_NETWORK_STATE)
│ │ ├── res/ # Strings, colors, Dark Theme
│ │ └── java/com/nav/android/
│ │ ├── MainActivity.kt # Lifecycle & ConnectivityManager reconnect hooks
│ │ ├── data/
│ │ │ ├── Models.kt # Data classes (Session, Message, SyncBatch, NodeStatus)
│ │ │ ├── CredentialStore.kt# SharedPreferences token & endpoint storage
│ │ │ ├── LocalOutboxStore.kt # Offline turn queue & optimistic cache
│ │ │ └── NavApiClient.kt # OkHttp HTTP client + SSE streaming parser
│ │ ├── sync/
│ │ │ └── SyncManager.kt # Delta sync & outbox reconciliation engine
│ │ └── ui/
│ │ ├── NavViewModel.kt # State management (sessions, messages, pairing, sync)
│ │ └── NavMobileApp.kt # Material 3 UI (Drawer, Chat, Pairing, Dark Palette)
│ └── test/java/com/nav/android/
│ └── NavAndroidClientTest.kt # Hermetic unit tests
```

---

## 3. Protocol Alignment & Feature Implementation

### 3.1 Pairing Protocol
1. User receives an 8-character challenge code from the Desktop NAV node (`POST /api/v1/devices/pairing/challenge`).
2. User enters the code and device name in the Android pairing tab.
3. Android invokes `POST /api/v1/devices/pairing/claim` with `{ "challenge_code": code, "device_name": name, "device_type": "android" }`.
4. Response returns `device_id` and unique `token`.
5. Stored securely in `CredentialStore` (Android `EncryptedSharedPreferences` / `SharedPreferences`) and applied to all subsequent requests.

### 3.2 SSE Streaming & Real-Time Interaction
- Submits conversation turns via `POST /api/v1/sessions/{session_id}/messages` with `stream: true`.
- Parses SSE data frames (`event: token`, `event: done`, `event: error`) using OkHttp EventSource logic to render streaming tokens in real time.
- If network fails mid-turn, enqueues turn to `LocalOutboxStore` for sync reconciliation.

### 3.3 Offline Outbox & Sync Reconciliation
- Turns created while offline or disconnected are stored in `LocalOutboxStore` with optimistic `isPendingSync: true` UI indicators.
- When network becomes available or user foregrounds the app, `SyncManager.reconcile()` packages all pending outbox operations into `SyncBatch(device_id, operations)` and posts them to `POST /api/v1/sync/batch`.
- Server returns `acknowledged_ids`. Only acknowledged operation IDs are removed from the local outbox.
- Fetches new deltas from Private Core via `GET /api/v1/sync/deltas?since={last_sync_timestamp}`.

### 3.4 Revocation & Error Handling
- If Private Core returns `HTTP 401` or `HTTP 403` (device revoked or invalid token), `NavApiClient` surfaces the error.
- `NavViewModel` flags `isRevoked = true` and clears credentials, prompting the user to unpair or re-pair.

---

## 4. Problems Encountered and Engineering Mitigations

During the development, build, and packaging of the Android NAV node, several technical challenges were encountered and systematically resolved:

| # | Challenge | Root Cause | Engineering Mitigation |
|---|---|---|---|
| **1** | **Java Version Mismatch** | Default `java.exe` on system `PATH` was Oracle JDK 25.0.5, which is unsupported by Android Gradle Plugin (AGP) 8.5.0 and Gradle 8.7. | Explicitly pinned `org.gradle.java.home=C:/Users/ragha/.tools/jdk-21` in `android/gradle.properties` and configured `$env:JAVA_HOME` to point to Eclipse Temurin OpenJDK 21 LTS (`C:\Users\ragha\.tools\jdk-21`). |
| **2** | **Stubbed `org.json` in Unit Tests** | Android SDK `org.json` classes (`JSONObject`, `JSONArray`) are stubbed out as empty/throwable in pure JVM unit test runners (`testDebugUnitTest`). | Added `testImplementation("org.json:json:20240303")` to `android/app/build.gradle.kts`, allowing full JSON payload serialization tests to run hermetically on JVMs without requiring an emulator or Robolectric. |
| **3** | **Gradle Wrapper Download Socket Timeout** | Gradle's built-in bootstrap downloader encountered a 10-second socket timeout when fetching `gradle-8.7-bin.zip` from `services.gradle.org`. | Downloaded the verified Gradle 8.7 distribution package and SHA256 checksum directly to `~/.gradle/wrapper/dists/` with proper connection buffering. |
| **4** | **Kotlin Compose Plugin Compatibility** | The standalone plugin ID `org.jetbrains.kotlin.plugin.compose` is only valid for Kotlin 2.0+. In Kotlin 1.9.24, applying this ID caused build failure `Plugin not found`. | Configured standard Kotlin 1.9.24 Compose tooling via `buildFeatures { compose = true }` and `composeOptions { kotlinCompilerExtensionVersion = "1.5.14" }` in `android/app/build.gradle.kts`. |
| **5** | **D8 Dexer / JVM OutOfMemoryError** | AGP D8 dexer and global synthetics merging forked sub-JVMs that defaulted to a 512MB heap limit, causing `java.lang.OutOfMemoryError: Java heap space` and GC thrashing during `assembleDebug`. | Configured `org.gradle.jvmargs=-Xmx2048m -XX:MaxMetaspaceSize=512m` in `gradle.properties` and set `_JAVA_OPTIONS="-Xmx2048m"` and `GRADLE_OPTS="-Xmx2048m"` in the execution environment so D8 compilation workers have sufficient memory. |

---

## 5. Verification & Quality Gates

1. **Hermetic JVM Unit Tests**:
   - `testDebugUnitTest` executed 23 actionable tasks and passed:
     - `credentialStore_defaultsUnpaired_andPersistsInMemory`
     - `localOutboxStore_enqueuesAndRemovesOnlyAcknowledgedIds`
     - `syncManager_rejectsWhenUnpaired`
     - `localOutboxStore_cachesMessagesWithPendingFlag`
2. **Build & Packaging**:
   - `assembleDebug` executed 35 actionable tasks and produced the installable debug APK:
     - **Location**: `android/app/build/outputs/apk/debug/app-debug.apk`
     - **Size**: 16,182,211 bytes (~16.18 MB)
