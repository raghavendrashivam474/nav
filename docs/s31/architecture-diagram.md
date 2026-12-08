# NAV Architecture Diagrams (S31.2)

## 1. High-Level System Topology (Mermaid)

```mermaid
graph TD
    subgraph Interfaces ["Interface Layer"]
        CLI[CLI / API Client]
        Presence[Terminal Presence Renderer]
        Voice[Voice Pipeline: Whisper STT + pyttsx3 TTS]
        Interaction[Interaction Layer: Work Control & Session]
    end

    subgraph CorePlane ["Core Runtime & Security Plane"]
        Orchestrator[NAV Orchestrator]
        Security[Security Service & PolicyEngine]
        Registry[Capability Registry]
        Context[ContextStore & ContextManager]
        Environment[Environment & Identity Registry]
    end

    subgraph AIGatewaySubsystem ["AI Subsystem (ai/)"]
        Router[Model Router: Cost / Quality / Privacy]
        Gateway[Default AI Gateway]
        Ollama[Ollama Provider: Local]
        OpenAI[OpenAI Provider: Hosted]
    end

    subgraph CognitiveCapabilities ["Cognitive Capabilities (capabilities/)"]
        S23[S23: External Information]
        S24[S24: Evidence Layer]
        S25[S25: Evidence Synthesis]
        S26[S26: Comparison Engine]
        S27[S27: Reasoning Engine]
        S28[S28: Decision Engine]
        S29[S29: Action Engine]
        S30[S30: Observation Engine]
    end

    subgraph HistoricalCapabilities ["Specialized Subsystems"]
        Memory[Memory Service & SQLite Repo]
        Research[Research Pipeline & Investigation Repo]
        Work[Work Planner & SQLite Repo]
    end

    subgraph StoragePlane ["Persistence Plane (data/)"]
        DB_Mem[(nav_memory.db)]
        DB_Work[(nav_work.db)]
        DB_Inv[(nav_investigations.db)]
    end

    CLI --> Orchestrator
    Voice --> Interaction --> Orchestrator
    Orchestrator --> Security
    Security -->|Authorized| Registry
    Registry --> S23 & S24 & S25 & S26 & S27 & S28 & S29 & S30
    Registry --> Memory & Research & Work

    S23 -->|Provides data| S24 -->|Structures claims| S25 -->|Detects relations| S26
    S26 -->|Feeds comparisons| S27 -->|Constructs inferences| S28
    S28 -.->|Optional decision_id| S29
    S29 -.->|Optional action_id| S30

    S27 & S28 --> Gateway
    Gateway --> Router --> Ollama & OpenAI

    Memory --> DB_Mem
    Work --> DB_Work
    Research --> DB_Inv
```