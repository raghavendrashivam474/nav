# S-NIM-00 Deliverable 09: Target Manifestation Architecture & Blueprint

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Lead Cognitive & System Architect  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Executive Summary

This document defines the **Target Manifestation Architecture** for the NAV Initial Manifestation (**NIM**). The architecture preserves 100% of the cognitive foundations built across S1–S30, retains the Sx1 deterministic fail-closed security boundary, and introduces a modern, high-performance, cross-platform manifestation surface.

The target architecture is structured into six strictly decoupled layers:

1. **Manifestation Surfaces (Presentation)**: Tauri v2 desktop shell and React/Tailwind PWA web client with zero execution authority.
2. **API & Network Trust Boundary**: FastAPI application entrypoint with strict token authentication, reserved parameter stripping, CORS isolation, and SSE/WebSocket streaming.
3. **Core Orchestration & Context Spine**: `InteractionLayer`, `ContextManager`, `MemoryContextIntegrator`, `SecurityService`, and `Orchestrator`.
4. **Capability Foundation**: Frozen, reusable capabilities (S3 Cognition, S6/S13 Memory, S7/S10 Research, S26 Comparison, S27 Reasoning, S28 Decision, S29 Action, S30 Observation).
5. **AI Model Plane**: `AIGateway` supporting both synchronous and asynchronous token streaming with local Ollama and cloud fallback providers.
6. **Persistence Layer**: Lightweight, auditable, local SQLite databases (`nav_memory.db`, `nav_context.db`, `nav_investigations.db`).

---

## 2. Target Architecture Diagram

```mermaid
graph TB
    subgraph Clients["MANIFESTATION SURFACES (Zero Execution Authority)"]
        UI_Desktop["Tauri v2 Desktop App<br/>(Win / macOS / Linux)"]
        UI_Web["Web / Mobile PWA<br/>(React + Tailwind + Lucide)"]
        UI_Audio["Web Audio API<br/>(Mic + VAD + Stream Player)"]
        UI_Presence["Presence Renderer<br/>(Reactive State Orb / Lottie)"]
    end

    subgraph Boundary["API & NETWORK TRUST BOUNDARY (FastAPI + Uvicorn)"]
        API_Auth["Session Auth & CORS Guard<br/>(Bearer Token + Strip '_' keys)"]
        API_HTTP["REST Endpoints<br/>(/api/v1/interact, /context, /control)"]
        API_SSE["SSE Token Stream<br/>(/api/v1/interact/stream)"]
        API_WS["Realtime Voice WS<br/>(/api/v1/voice/realtime)"]
    end

    subgraph CoreEngine["NAV CORE RUNTIME ENGINE (Python 3.12)"]
        Interaction["InteractionLayer (S19)<br/>(Session, State Machine, Work Control)"]
        ContextMgr["ContextManager (S11/S12)<br/>(User, Session, Personal Context)"]
        MemIntegrator["MemoryContextIntegrator (S14)<br/>(Relevance Query & Multi-factor Ranking)"]
        Security["SecurityService (S20/Sx1)<br/>(Deterministic Policy Engine + Fail-Closed)"]
        Orchestrator["Orchestrator (Core Spine)<br/>(Capability Dispatch + Security Gate)"]
        Registry["CapabilityRegistry<br/>(Thread-Safe Capability Lookup)"]
    end

    subgraph Capabilities["CAPABILITY FOUNDATION (S1-S30)"]
        Cognition["CognitionCapability (S3)<br/>(Streaming Prompt Assembly + Persona)"]
        Research["ResearchPipeline (S7/S10)<br/>(Discovery -> Fetch -> Extract -> Synthesize)"]
        MemoryCap["MemoryCapability (S6/S13)<br/>(Typed Semantics, Supersede, Lifecycle)"]
        CognitiveSpine["Cognitive Capabilities (S26-S30)<br/>(Comparison, Reasoning, Decision, Action, Observation)"]
        VoiceSTT["WhisperSTT (S4/S19)<br/>(faster-whisper 16kHz Mono)"]
        VoiceTTS["Neural/Piper TTS (S4/S19)<br/>(Sentence-Chunked Audio Buffer)"]
    end

    subgraph AI["AI MODEL PLANE"]
        AIGateway["AIGateway (S3)<br/>(Async Stream + Sync Generate)"]
        OllamaProvider["OllamaProvider (Local LLM)<br/>(qwen2.5:7b / llama3 / mistral)"]
        CloudProvider["CloudProvider (Fallback)<br/>(OpenAI / Anthropic Compatible)"]
    end

    subgraph Persistence["PERSISTENCE LAYER (Local SQLite)"]
        DB_Mem[("nav_memory.db<br/>(Memories & Semantics)")]
        DB_Context[("nav_context.db<br/>(Projects, Goals, Sessions)")]
        DB_Research[("nav_investigations.db<br/>(Evidence & Synthesis)")]
    end

    UI_Desktop --> API_Auth
    UI_Web --> API_Auth
    UI_Audio <--> API_WS
    UI_Presence <--> API_SSE

    API_Auth --> API_HTTP
    API_Auth --> API_SSE
    API_Auth --> API_WS

    API_HTTP --> Interaction
    API_SSE --> Interaction
    API_WS --> VoiceSTT
    API_WS <--> VoiceTTS

    Interaction --> ContextMgr
    Interaction --> Orchestrator
    ContextMgr --> MemIntegrator
    MemIntegrator --> MemoryCap

    Orchestrator --> Security
    Security --> Registry
    Registry --> Cognition
    Registry --> Research
    Registry --> MemoryCap
    Registry --> CognitiveSpine

    Cognition --> AIGateway
    AIGateway --> OllamaProvider
    AIGateway --> CloudProvider

    MemoryCap --> DB_Mem
    ContextMgr --> DB_Context
    Research --> DB_Research
```

---

## 3. End-to-End Interaction Execution Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant UI as Manifestation UI (Tauri / Web)
    participant API as API Gateway (FastAPI)
    participant Sec as SecurityService (Sx1)
    participant Int as InteractionLayer
    participant Ctx as ContextManager (S12)
    participant Mem as MemoryIntegrator (S14)
    participant Cog as CognitionCapability
    participant AI as AIGateway (Ollama Stream)
    participant TTS as Neural TTS Provider

    User->>UI: Speaks utterance or submits prompt
    activate UI
    UI->>API: POST /api/v1/interact/stream (Prompt + SessionID)
    activate API
    API->>Sec: Validate Token & Strip reserved "_" params
    Sec-->>API: Validated Actor Context (User, trust=0)
    
    API->>Int: process_input(InteractionInput)
    activate Int
    Int->>Int: Set session.is_thinking = True
    Int-->>API: Emit PresenceFrame(state=THINKING)
    API-->>UI: SSE: event: presence_state (THINKING)

    Int->>Ctx: get_context(session_id, user_id)
    Ctx-->>Int: NavContext (PersonalContext: Projects, Goals)

    Int->>Mem: build_snapshot(nav_context, prompt)
    Mem-->>Int: ContextualSnapshot (Ranked active memories)

    Int->>Cog: invoke(Request with snapshot + history)
    activate Cog
    Cog->>AI: generate_stream(system_prompt, context, prompt)
    activate AI

    loop Token Streaming & Sentence Buffering
        AI-->>Cog: Yield token chunk
        Cog-->>API: Yield token chunk
        API-->>UI: SSE: event: token_chunk (delta)
        UI-->>User: Streaming text in chat UI
        
        opt Sentence Boundary Reached (". ", "? ", "\n")
            Cog->>TTS: synthesize(sentence_text)
            TTS-->>API: AudioOutput (WAV buffer)
            API-->>UI: WS / SSE: audio_chunk
            UI-->>User: Speaks sentence via Web Audio API
        end
    end

    AI-->>Cog: Stream complete (Finish reason: stop)
    deactivate AI
    Cog-->>Int: Response(reply, updated_state)
    deactivate Cog

    Int->>Ctx: update_conversation_context(conversation_id)
    Int->>Int: Set session.is_thinking = False, is_responding = False
    Int-->>API: Emit PresenceFrame(state=IDLE)
    API-->>UI: SSE: event: presence_state (IDLE)
    deactivate Int
    deactivate API
    deactivate UI
```

---

## 4. Key Architectural Guarantees & Invariants

- **Security Fail-Closed Posture**: All requests traversing the HTTP/WebSocket boundary must be authenticated and stripped of internal metadata (`_*`). `Orchestrator` always evaluates policy via `SecurityService` before capability dispatch.
- **Deterministic Context Integration**: Context assembly is strictly read-only and resilient. Memories are filtered by lifecycle (`ACTIVE` only) and ranked by S13 semantics before entering the LLM prompt.
- **Full Backward Compatibility**: All existing capabilities (S23 External Info, S24 Evidence, S25 Synthesis, S26 Comparison, S27 Reasoning, S28 Decision, S29 Action, S30 Observation) remain untouched and callable through `Orchestrator.route_request()`.
- **Client Agnosticism**: The frontend client contains zero cognitive logic. If the UI client is swapped or restarted, all state remains safely preserved in the backend SQLite stores.