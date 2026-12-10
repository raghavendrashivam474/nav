# S-NIM-03: Document 05 — Desktop Node Implementation

## 1. What Was Built

### 1.1 Native Layer (`src-tauri/src/lib.rs`)
**Preserved:** `get_node_status`, `set_device_credentials`, `set_execution_mode` (same names/signatures, extended only).

**Added:**
- `clear_device_credentials` -> clears id/token, persists, returns fresh `NodeStatus`. Used for unpair + revoked-device recovery.
- `set_core_endpoint` -> validates `http://|https://` prefix, trims trailing `/`, persists, returns `NodeStatus`.
- `get_auth_token` -> returns `Option<String>` token for API client header construction. Raw token never appears in `NodeStatus`.

**Persistence:**
- `AppState::new(PathBuf)` loads `DeviceConfig` from disk on startup, `persist()` writes pretty JSON on every mutation.
- Path: `%APPDATA%\.nav-desktop\device_config.json` (Windows) / `$HOME/.nav-desktop/device_config.json` (Unix) / temp-dir fallback.
- `Mutex<DeviceConfig>` retained for thread-safe Tauri state.

**Policy validation:**
- `set_execution_mode` normalizes to uppercase and rejects anything outside `ADAPTIVE | LOCAL_ONLY | PRIVATE_CORE`. Frontend cannot invent modes that bypass the router contract.

**Tests (`cargo test`):**
- `test_default_node_status_unpaired` — fresh state is unpaired, ADAPTIVE, `http://127.0.0.1:8000`.
- `test_persistence_across_restart` — write credentials + LOCAL_ONLY, drop state, reload from same path, assert paired + values survive. Cleans up temp dir.
- Result: `2 passed, 0 failed`.

### 1.2 Frontend Types (`ui/src/types/api.ts`)
- Aligned with authoritative Pydantic schemas: `SessionResponse.turns_count` (was `turn_count`), `SessionResponse.status` (was `state`), `last_activity_at`, `MessageResponse`.
- Kept `SessionSummary` / `MessageTurn` as type aliases so existing components compile during migration.
- Added: `NodeStatus`, `PairingChallengeResponse`, `ClaimPairingRequest/Response`, `DeviceResponse/List`, `OutboxOperation`, `OperationResult`, `SyncDeltaItem/Package`.

### 1.3 API Client (`ui/src/services/api.ts`)
- Tauri-first with web fallback: `tauriInvoke()` probes `window.__TAURI_INTERNALS__.invoke` then `window.__TAURI__.core.invoke`, falls back to `localStorage` when running under plain `vite dev`.
- No new npm dependencies introduced (per preservation rule 6.2).
- Auth resolution order: native `get_auth_token` -> `localStorage nav_device_token` -> `nav-dev-secret-token` (matches backend `DEFAULT_DEV_TOKEN`).
- Base URL resolution: native `DeviceConfig.core_endpoint` via `get_node_status()`, replaces all hardcoded relative `/api/v1/...` paths.
- New functions: `getNodeStatus`, `setDeviceCredentials`, `clearDeviceCredentials`, `setExecutionMode`, `setCoreEndpoint`, `createPairingChallenge`, `claimPairing` (auto-persists credentials via IPC), `fetchDevices`, `revokeDevice`, `reconcileSyncBatch`, `deleteSession`.
- `streamMessage` now maps 401/403 to explicit re-pair guidance and preserves SSE `start/token/done/error` handling.

### 1.4 UI (`App.tsx` + Components)
- `StatusIndicator`: dual badge — pairing state (paired/unpaired + execution mode, click opens settings) + Core health.
- `DeviceSettingsModal` (new): 3 tabs — Node Status & Policy (status grid, execution-mode selector, endpoint editor, unpair), Device Pairing (claim form + generate-code-for-Android panel), Synchronization (manual `reconcileSyncBatch` trigger with delta count feedback).
- `SessionSidebar`: uses `turns_count` + `status`.
- `App.tsx`: loads `NodeStatus` on mount, passes refresh callback to modal.

## 2. Gaps Closed
- GAP-01 (hardcoded token + relative URLs) -> dynamic endpoint + IPC-backed Bearer.
- GAP-02 (schema drift) -> types mirror backend schemas.
- GAP-03 (volatile config) -> file persistence + restart test.
- GAP-04 (no pairing/sync UI) -> modal + status affordances.

## 3. Credential-Storage Risk Note (Task 1.3 Requirement)
**Current state:** `device_config.json` stores `device_token` as JSON plaintext with default OS file permissions. This survives restart (required for D08/D09) but is NOT hardened storage.

**Why shipped as interim:** avoids pulling `tauri-plugin-stronghold`, `keyring`, or OS-credential crates mid-sprint without an ADR + migration path; keeps diff reviewable and `cargo test` hermetic.

**Proposed secure migration (requires ADR before implementing):**
1. Add `tauri-plugin-store` or `keyring` dependency with documented justification.
2. On first launch after upgrade: read plaintext token, write to OS keychain (Windows Credential Manager / macOS Keychain / Secret Service), then rewrite JSON with token field redacted + `credential_ref`.
3. Keep `get_auth_token` signature unchanged so frontend is unaffected.
4. Add negative test: config file on disk must not contain `nav_tok_` substring after migration.

Until that ADR lands: never commit the config file, never log tokens (only `device_id`), and treat the desktop profile directory as sensitive.

## 4. Verification
- `cargo test`: 2 passed.
- `npm run build`: clean (34 modules).
- Backend untouched by this change — no Python regression risk. Full `pytest` re-run scheduled at Phase 5 gate.

## 5. Integration Contract Used
- `POST /api/v1/devices/pairing/challenge` (auth) -> `POST /api/v1/devices/pairing/claim` (public) -> Bearer on all protected routes.
- `GET /api/v1/sessions`, `POST /api/v1/sessions/{id}/messages` (SSE), `POST /api/v1/sync/batch`.
- No parallel auth, ledger, or sync implementations introduced.
