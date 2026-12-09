# S-NIM-02: Desktop NAV Node Architecture (Tauri v2)

## 1. Architectural Role
The Desktop NAV Node acts as a first-class participant in the NAV topology. Built with Tauri v2, it combines a lightweight native Rust container with a React web presentation layer and an embedded Python/Rust execution adapter.

## 2. Desktop Responsibilities & Storage
- **Local Outbox & Ledger Cache**: Maintains an encrypted local SQLite store (`desktop_edge.db`) containing `client_outbox`, locally cached conversation turns, and synced personal context.
- **Local AI Execution**: Interfaces with local Ollama / llama.cpp instances for offline or `LOCAL_ONLY` prompt completions.
- **IPC Bridge**: Secure message-passing bridge between frontend React components and native OS capabilities (file system access, local audio streams, background sync timer).
- **Core Proxy**: Transparently proxies high-complexity cognitive requests to the Private NAV Core when network connectivity and privacy policy permit.