# S-NIM-00 Deliverable 07: Cross-Platform & Manifestation Surface Assessment

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Client & Platform Systems Architecture  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Executive Summary

NAV v2.9 has operated strictly as a terminal-driven Python library. It possesses rich interaction state modeling (`interfaces/interaction/`) and visual presence state derivation (`interfaces/presence/`), but currently renders visual presence solely via ASCII frames to standard output (`TerminalPresenceRenderer`). There is no GUI, no web surface, no HTTP/WebSocket server, and no cross-platform client shell.

To bring NAV into its true manifestation (the **NIM — NAV Initial Manifestation**) across Desktop (Windows, macOS, Linux) and Mobile (iOS, Android, PWA), this assessment defines:

1. **Architectural Separation**: A Headless Backend Runtime exposing an OpenAPI/WebSocket contract, coupled with lightweight, stateless presentation clients.
2. **Strict Boundary Invariant**: **Zero cognitive, orchestration, or security logic lives in frontend clients.** The client is strictly an I/O surface rendering `PresenceFrame`, streaming audio, and capturing user intent.
3. **Client Technology Recommendation**: **Tauri v2 + React/TypeScript/Tailwind CSS** (for Desktop and Mobile packaging) alongside a standard PWA browser deployment, sharing 100% of the frontend codebase.
4. **Local-First & Distributed Topology**: Support for running both backend and UI on the same machine (standalone local mode with Ollama), or running the backend on a home server/workstation with remote web/mobile clients over encrypted tunnels.

---

## 2. Assessment of Current Manifestation Assets

### 2.1 Presence & Interaction Modeling
NAV already contains a mature, spec-compliant presence architecture (`interfaces/presence/` and `interfaces/interaction/`):

- **Visual Presence States (`PresenceState`)**: `IDLE`, `LISTENING`, `THINKING`, `WORKING`, `WAITING_FOR_INPUT`, `WAITING_FOR_APPROVAL`, `PAUSED`, `RESPONDING`, `COMPLETED`, `ERROR`.
- **State Derivation (`interaction_state_to_presence_state`)**: Pure, deterministic mapping from `NAVInteractionState` to `PresenceState`.
- **Presence Frame Protocol (`PresenceFrame`)**: Immutable snapshot packaging active state, activity strip (`InteractionActivity`), current utterance, and focused work ID.
- **Renderer Contract (`PresenceRenderer`)**: Protocol requiring `render(frame: PresenceFrame) -> None`.

### 2.2 Terminal Renderer Limitation
`TerminalPresenceRenderer` prints ASCII block art to `sys.stdout`. While valuable for headless CLI debugging and automated test assertion, it cannot fulfill conversational presence, rich markdown synthesis rendering, audio waveform visualization, or touch/mouse control.

---

## 3. Client-Server Architecture & Communication Protocols

To preserve clean boundaries, the system is decoupled into two primary tiers:

```text
┌────────────────────────────────────────────────────────────────────────┐
│ MANIFESTATION CLIENTS                                                  │
│ Desktop (Tauri: Win/macOS/Linux) │ Mobile / Web (PWA / Browser)        │
│ - React + TypeScript + Tailwind UI                                     │
│ - Web Audio API (Mic capture, PTT, dynamic waveform, buffer playback)  │
│ - Reactive Presence Renderer (Lottie / SVG / CSS State Orb)            │
│ - Markdown + Citation Viewer + Goal Control Panel                      │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                       HTTP / SSE / WebSocket IPC
                                    │
┌───────────────────────────────────▼────────────────────────────────────┐
│ NAV HEADLESS RUNTIME (Python 3.12)                                     │
│ FastAPI + Uvicorn Application Entrypoint                               │
│                                                                        │
│ Endpoints:                                                             │
│ - POST /api/v1/interact         (Text interaction entry)               │
│ - GET  /api/v1/interact/stream  (SSE: token stream + presence)         │
│ - WS   /api/v1/voice/realtime   (Bidirectional audio & control)        │
│ - GET  /api/v1/presence/state   (Current PresenceFrame)                │
│ - GET  /api/v1/context/projects (Active projects, goals)               │
│ - POST /api/v1/control/action   (APPROVE / REJECT / PAUSE / RES)       │
│                                                                        │
│ Spine: Orchestrator + InteractionLayer + ContextManager + Sx1 Guard    │
└────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Protocol Matrix

| Channel | Protocol | Payload | Purpose | Latency Target |
| :--- | :--- | :--- | :--- | :--- |
| **Command / Control** | HTTP POST | JSON (`InteractionInput`) | Utterance submission, goal approvals, session resets | < 50ms |
| **Token & State Stream** | Server-Sent Events (SSE) | JSON Event Stream | Realtime LLM token delivery, presence state transitions, research progress milestones | < 100ms TTFT |
| **Realtime Voice Stream** | WebSocket | Binary (Opus/PCM) + JSON | Streaming microphone frames, sentence-chunked TTS playback, instant barge-in cancellation | < 200ms round-trip |
| **Historical & Context Query** | HTTP GET | JSON | Fetching conversation history, active memories, personal projects/goals | < 30ms |

---

## 4. Technology Selection: Cross-Platform Client Evaluation

We evaluated four candidate stacks for the presentation layer against resource efficiency, platform reach, developer velocity, and binary size:

| Criterion | Tauri v2 + React | Electron + React | Flutter Desktop/Mobile | Native (Swift / WinUI / Kotlin) |
| :--- | :--- | :--- | :--- | :--- |
| **Binary Footprint** | **~10 – 15 MB** | ~150 – 220 MB | ~35 – 50 MB | ~15 – 30 MB per platform |
| **Idle Memory Footprint** | **~40 – 60 MB** | ~250 – 450 MB | ~80 – 120 MB | ~30 – 50 MB |
| **Cross-Platform Reach** | **Win, macOS, Linux, iOS, Android, Web** | Win, macOS, Linux (No mobile) | Win, macOS, Linux, iOS, Android, Web | Disjoint codebase per platform |
| **Code Sharing** | **100% shared React web app** | 100% shared (desktop only) | Single Dart codebase | 0% code sharing |
| **Web Audio / VAD Support** | Native Web Audio API + AudioWorklet | Native Web Audio API | Dart audio plugins (variable quality) | Platform native audio APIs |
| **Ecosystem & UI Velocity** | **Huge (Tailwind, Lucide, Framer Motion)** | Huge | Medium (Dart ecosystem) | Slow (fragmented tooling) |

### 4.1 Recommendation: Tauri v2 + React / TypeScript / Tailwind CSS
1. **Desktop Shell**: Tauri compiles to native OS binaries using the OS-provided webview (WebView2 on Windows, WebKit on macOS, WebKitGTK on Linux), avoiding the massive Chromium bundling penalty of Electron.
2. **Zero Code Duplication**: The React client runs identically as a standalone web app / PWA in any browser and inside the Tauri desktop/mobile wrapper.
3. **System Integration**: Tauri provides native system tray integration, global hotkeys (e.g., `Ctrl+Space` or `Cmd+Shift+Space` to summon NAV), and background daemon management.

---

## 5. Manifestation Surface Requirements

The UI must implement five core manifestation views:

1. **Conversational Stream**:
   - Clean, modern chat view with streaming markdown, syntax highlighting, and collapsible tool/capability execution blocks.
   - Evidence & Citation Cards displaying provenance (`source_url`, publication date, confidence badge) directly from S24/S25 data models.
2. **Presence Orb / Indicator**:
   - High-fidelity visual expression of `PresenceState` (animating smoothly across `IDLE`, `LISTENING`, `THINKING`, `WORKING`, `RESPONDING`, `WAITING_FOR_APPROVAL`).
   - Dynamic audio waveform visualization during listening and speaking.
3. **Personal Context & Goals Drawer**:
   - Realtime inspection and management of active Projects, Goals, Commitments, and Current Focus (backed by `core/contracts/context.py`).
4. **Approval & Intervention Banner**:
   - Unmissable UI banner appearing when `state == WAITING_FOR_APPROVAL` or `WAITING_FOR_INPUT`, offering one-click `APPROVE`, `REJECT`, or text revision.
5. **Research Progress Strip**:
   - Visual progress bar driven by `ProgressEvent` (Discovery, Retrieval, Extraction, Synthesis) with live source counters.

---

## 6. S-NIM-01 Implementation Roadmap

1. **Backend Application Entrypoint (`main.py`)**:
   - Instantiate FastAPI application.
   - Wire `Orchestrator`, `InteractionLayer`, `MemoryService`, `ContextManager`, and `AIGateway`.
   - Provide CORS, SSE, and WebSocket endpoints.
2. **Frontend Foundation (`ui/`)**:
   - Initialize Vite + React + TypeScript + Tailwind CSS project in the repository.
   - Implement WebSocket / SSE client transport hooks.
   - Implement the `PresenceRenderer` web component mapped to `PresenceState`.
3. **Packaging**:
   - S-NIM-01: Focus on Web / Browser / Localhost delivery first to establish rock-solid streaming and voice protocols.
   - S-NIM-02: Wrap in Tauri v2 for native desktop system tray and global hotkey summoning.