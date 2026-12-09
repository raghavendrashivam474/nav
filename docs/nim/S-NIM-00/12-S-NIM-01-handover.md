# S-NIM-00 Deliverable 12: S-NIM-01 Implementation Blueprint & Handover Specification

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Lead Systems Architect  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Executive Summary & Handover Mission

This document serves as the formal handover specification and execution blueprint for **Sprint S-NIM-01: Initial Manifestation Build**. 

S-NIM-00 has established baseline verification, audited 238 source files, validated 1,097 tests, mapped 100% of cognitive capabilities (S1–S30), confirmed fail-closed security (Sx1), and ratified 5 Architecture Decision Records (ADR-0021 to ADR-0025).

The mission of S-NIM-01 is to build the working NAV Initial Manifestation (**NIM**) without breaking any existing cognitive foundation or security boundary.

---

## 2. Epic & User Story Breakdown for S-NIM-01

### Epic 1: Headless Backend Runtime & Security API Gateway (ADR-0021)
- **Story 1.1**: Create `main.py` entrypoint launching a FastAPI/Uvicorn server with lifecycle handlers initializing `CapabilityRegistry`, `SecurityService`, `Orchestrator`, `InteractionLayer`, and `DefaultContextManager`.
- **Story 1.2**: Implement REST endpoints:
  - `POST /api/v1/interact` (synchronous turn)
  - `GET /api/v1/presence/state` (current `PresenceFrame`)
  - `GET /api/v1/context/personal` & `POST /api/v1/context/projects` (goals & projects)
  - `POST /api/v1/control/action` (human intervention: `APPROVE`, `REJECT`, `PAUSE`, `RESUME`)
- **Story 1.3**: Implement strict trust boundary middleware: strip all `_*` keys, enforce CORS allowlist, and validate session bearer tokens.

### Epic 2: Realtime Streaming & Conversation Runtime (ADR-0022, ADR-0023)
- **Story 2.1**: Implement `AIGateway.generate_stream()` and async streaming provider for Ollama (NDJSON parser).
- **Story 2.2**: Implement Server-Sent Events (SSE) endpoint `GET /api/v1/interact/stream` emitting `token_chunk`, `presence_state`, and `progress_milestone` events.
- **Story 2.3**: Implement `ConversationHistoryBuffer` with sliding-window token management and wire into `CognitionCapability`.
- **Story 2.4**: Wire `MemoryContextIntegrator` (S14) into `CognitionCapability` prompt construction, injecting active personal context and ranked memories.
- **Story 2.5**: Back `ContextStore` with SQLite persistence (`data/nav_context.db`).

### Epic 3: Realtime Voice & Audio Pipeline (ADR-0025)
- **Story 3.1**: Implement buffer-returning neural TTS provider (Piper ONNX / WAV stream) alongside `Pyttsx3TTS`.
- **Story 3.2**: Implement sentence-chunked streaming TTS buffer in the runtime.
- **Story 3.3**: Implement WebSocket endpoint `WS /api/v1/voice/realtime` supporting streaming audio uplink and sentence audio chunk downlink.
- **Story 3.4**: Implement instant barge-in cancellation protocol (`{"type": "cancel"}`).

### Epic 4: Cross-Platform Manifestation UI (ADR-0024)
- **Story 4.1**: Initialize Vite + React + TypeScript + Tailwind CSS application under `ui/`.
- **Story 4.2**: Implement Conversational Chat surface with streaming markdown, code highlighting, and citation cards.
- **Story 4.3**: Implement Reactive Presence Orb / Visualizer rendering `PresenceState` with fluid animations.
- **Story 4.4**: Implement Audio Push-to-Talk (PTT) with dynamic microphone waveform visualizer.
- **Story 4.5**: Implement Personal Context & Goal Control panel (view projects, approve/reject pending actions).

---

## 3. Prescriptive File Manifest for S-NIM-01

```text
NAV/
├── main.py                                # New FastAPI application entrypoint
├── runtime/                               # Headless backend runtime
│   ├── __init__.py
│   ├── app.py                             # FastAPI app factory & routes
│   ├── dependencies.py                    # Dependency injection (Orchestrator, etc.)
│   ├── security_middleware.py             # Token auth, CORS, parameter sanitization
│   ├── streaming.py                       # SSE & WebSocket stream handlers
│   ├── conversation.py                    # Conversation history buffer & windowing
│   └── audio_stream.py                    # Sentence chunking & TTS streaming
├── ai/
│   └── providers/
│       └── ollama_provider.py             # Add async stream method
├── core/
│   ├── context/
│   │   └── sqlite_store.py                # SQLite-backed ContextStore
│   └── contracts/
│       └── gateway.py                     # Add generate_stream() signature
├── interfaces/
│   └── voice/
│       └── tts/
│           └── piper_tts.py               # Neural buffer-returning TTS provider
└── ui/                                    # Cross-platform presentation layer
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── components/
        │   ├── PresenceOrb.tsx            # State-reactive presence indicator
        │   ├── ChatStream.tsx             # Streaming markdown conversation
        │   ├── VoiceController.tsx        # Push-to-talk & audio queue player
        │   ├── ContextDrawer.tsx          # Projects & goals viewer
        │   └── ApprovalBanner.tsx         # Human-in-the-loop approval gate
        ├── hooks/
        │   ├── useSSE.ts                  # Server-Sent Events hook
        │   └── useAudioStream.ts          # Web Audio API capture/playback
        └── types/
            └── presence.ts                # Matches PresenceState enum
```

---

## 4. Definition of Done (DoD) for S-NIM-01

1. **System Health**: All 1,097 baseline unit/integration tests continue to pass without regressions (`pytest`).
2. **Lint & Typing**: 100% clean check on `ruff` and `mypy` across all backend Python files.
3. **End-to-End Streaming**: Submitting a prompt via the UI or `curl /api/v1/interact/stream` streams tokens smoothly with Time-to-First-Token < 300ms on local Ollama.
4. **Context Injection**: Asking a question referencing active projects or stored memories reflects accurate recall in the streaming response.
5. **Realtime Voice**: Pressing Push-to-Talk captures audio, transcribes via Whisper, streams the LLM response, and speaks the answer via sentence-chunked TTS with Time-to-First-Audio < 1.8s.
6. **Human Approval Gate**: Sensitive actions (`work.cancel`, `work.delete`) display the Approval Banner in the UI and halt until explicitly approved.
7. **Security Boundary Integrity**: All Sx1 adversarial red-team test campaigns pass against the active runtime.
