```mermaid
flowchart TB
    classDef impl fill:#e6f4ea,stroke:#137333,stroke-width:1.5px,color:#0d652d;
    classDef partial fill:#fef7e0,stroke:#b06000,stroke-width:1.5px,color:#8c4b00;
    classDef proposed fill:#f1f3f4,stroke:#5f6368,stroke-width:1.5px,stroke-dasharray: 5 5,color:#3c4043;

    subgraph Entry["Entry Points & Interfaces (interfaces/)"]
        DEMO["Demo Scripts (demo_s6..s19.py)"]:::partial
        VOICE_IF["VoiceInterface / InteractionVoiceAdapter\n(interfaces/voice/)"]:::impl
        PRESENCE["TerminalPresenceRenderer\n(interfaces/presence/)"]:::impl
        INT_LAYER["InteractionLayer & Session\n(interfaces/interaction/)"]:::impl
    end

    subgraph Core["Core Runtime & Security Plane (core/)"]
        ORCH["Orchestrator.route_request\n(core/orchestration/orchestrator.py)"]:::impl
        REG["CapabilityRegistry\n(core/capabilities/registry.py)"]:::impl
        SEC["SecurityService + PolicyEngine (Sx1)\n(core/security/)"]:::impl
        CTX["DefaultContextManager & ContextStore\n(core/context/)"]:::impl
        ENV["Device & Runtime Registry\n(core/environment/)"]:::impl
        CONTRACTS["16 Frozen Domain Contracts\n(core/contracts/)"]:::impl
    end

    subgraph CapCog["Cognitive Capabilities (S23-S30)"]
        S23["S23 ExternalInformationCapability\n(capabilities/external_information/)"]:::impl
        S24["S24 EvidenceService & Store\n(capabilities/evidence/)"]:::impl
        S25["S25 EvidenceSynthesizer\n(capabilities/evidence/synthesis.py)"]:::impl
        S26["S26 ComparisonCapability\n(capabilities/comparison/)"]:::impl
        S27["S27 ReasoningCapability\n(capabilities/reasoning/)"]:::impl
        S28["S28 DecisionCapability\n(capabilities/decision/)"]:::impl
        S29["S29 ActionCapability\n(capabilities/action/)"]:::impl
        S30["S30 ObservationCapability\n(capabilities/observation/)"]:::impl
        LOOP["Autonomous S28->S29->S30->S27 Loop\n(docs/s32/cognitive-integration-contract-proposal.md)"]:::proposed
    end

    subgraph CapSub["Core Domain Subsystems (capabilities/)"]
        COG["CognitionCapability\n(capabilities/cognition/cognition.py)"]:::impl
        RES["ResearchCapability & InvestigationService\n(capabilities/research/)"]:::impl
        MEM["MemoryCapability & MemoryService\n(capabilities/memory/)"]:::impl
        WORK["WorkCapability & WorkService\n(capabilities/work/)"]:::impl
    end

    subgraph AIPlane["AI Gateway & Routing (ai/)"]
        GW["DefaultAIGateway\n(ai/gateway/default_gateway.py)"]:::impl
        ROUTER["ModelRouter\n(ai/routing/router.py)"]:::impl
        OLLAMA["OllamaProvider\n(ai/providers/ollama_provider.py)"]:::impl
        OPENAI["OpenAIProvider\n(ai/providers/openai_provider.py)"]:::impl
    end

    subgraph Storage["Persistence Layer (SQLite & In-Memory)"]
        DB_MEM[("SQLite: nav_memory.db\n(SQLiteMemoryRepository)")]:::impl
        DB_RES[("SQLite: nav_investigations.db\n(SQLiteInvestigationRepository)")]:::impl
        DB_WORK[("SQLite: nav_work.db\n(SQLiteWorkRepository)")]:::impl
        MEM_CACHE["In-Memory Stores:\nContextStore, EvidenceStore, ResearchCache"]:::impl
    end

    DEMO --> INT_LAYER
    VOICE_IF --> INT_LAYER
    INT_LAYER --> PRESENCE
    INT_LAYER --> ORCH
    ORCH --> SEC
    ORCH --> REG
    REG --> COG & RES & MEM & WORK
    REG --> S23 & S26 & S27 & S28 & S29 & S30
    S23 --> S24 --> S25 --> S26 --> S27 --> S28
    S28 -.-> LOOP
    LOOP -.-> S29 & S30 & S27
    COG & RES & S26 & S27 & S28 & WORK --> GW
    GW --> ROUTER --> OLLAMA & OPENAI
    COG --> CTX
    CTX --> MEM
    MEM --> DB_MEM
    RES --> DB_RES
    WORK --> DB_WORK
```