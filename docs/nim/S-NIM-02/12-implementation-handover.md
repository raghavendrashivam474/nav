# S-NIM-02: Implementation Handover & Component Architecture

## 1. Component Wiring Summary
- `core/device/sqlite_device_repo.py` & `core/device/service.py`: Provides cryptographic device pairing and token authentication.
- `core/ledger/sqlite_ledger_repo.py` & `core/ledger/hydration_service.py`: Provides durable conversation persistence.
- `core/orchestration/adaptive_router.py`: Implements 7-step privacy-hardened routing across local and private core providers.
- `core/sync/sqlite_sync_repo.py` & `core/sync/service.py`: Implements outbox delta synchronization and domain conflict resolution.
- `runtime/application_container.py`: Dependency injection container orchestrating all repositories and services.
- `api/app.py`: FastAPI server exposing `/api/v1/devices`, `/api/v1/conversation`, `/api/v1/sync`, `/api/v1/sessions`, and `/health`.

## 2. Invariants Preserved
- `Orchestrator` and `InteractionLayer` core contracts remain unchanged.
- Sx1 `SecurityService` security plane unchanged and actively enforces device/action authorization.
- Zero unreviewed schema breaks.