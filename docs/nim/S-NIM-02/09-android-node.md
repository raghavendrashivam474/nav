# S-NIM-02: Android NAV Node Architecture

## 1. Edge Node Model
The Android NAV Node is designed for ultra-low latency mobile interactions, edge continuity, and hands-free voice operations.

## 2. Mobile Architecture & Storage
- **Local SQLite / Room Store**: Persists local outbox queue and cached session headers.
- **Background Sync Worker**: Android `WorkManager` triggers idempotent outbox reconciliation upon network transition from disconnected to connected.
- **Edge Inference**: Supports lightweight on-device quantization models (e.g. MediaPipe / llama.cpp Android) for simple queries and offline fallbacks.
- **Pairing Handshake**: Pairs with Private NAV Core using numeric challenge codes or QR-encoded pairing tokens.