# S-NIM-04 — Research Architecture & Data Flow

## 1. System Context & Component Interaction

```text
                           ┌───────────────────────────┐
                           │   Client (UI / Android)   │
                           └─────────────┬─────────────┘
                                         │ POST /sessions/{id}/messages (SSE)
                                         ▼
                           ┌───────────────────────────┐
                           │ api/routes/conversation.py│
                           └─────────────┬─────────────┘
                                         │
                             [Intent Assessment]
                                ┌────────┴────────┐
                                │                 │
                       (Direct Conversation)  (Research Required)
                                │                 │
                                ▼                 ▼
                      ┌───────────────────┐ ┌───────────────────────────┐
                      │ Cognition / AI GW │ │   ResearchCapability      │
                      └───────────────────┘ └─────────────┬─────────────┘
                                                          │
                                                    [Orchestration]
                                                          │
                                         ┌────────────────┴────────────────┐
                                         ▼                                 ▼
                               ┌───────────────────┐             ┌───────────────────┐
                               │  SearchRouter /   │             │ SafeHttpxRetriever│
                               │  DuckDuckGoSearch │             │ (SSRF Protected)  │
                               └─────────┬─────────┘             └─────────┬─────────┘
                                         │ Candidates                      │ Content
                                         └────────────────┬────────────────┘
                                                          │
                                                          ▼
                                            ┌───────────────────────────┐
                                            │     EvidenceExtractor     │
                                            │ (<untrusted_source_data>) │
                                            └─────────────┬─────────────┘
                                                          │
                                                          ▼
                                            ┌───────────────────────────┐
                                            │    EvidenceSynthesizer    │
                                            │   (Findings & Citations)  │
                                            └─────────────┬─────────────┘
                                                          │
                                                          ▼
                                            ┌───────────────────────────┐
                                            │  Progress & Ledger Store  │
                                            │ (TurnRecord & Citations)  │
                                            └───────────────────────────┘

```

## 2. Key Invariants Preserved

* **Data vs Instruction Separation:** Retrieved text is enclosed in `<untrusted_source_data>` tags.
* **Fail-Closed Network Safety:** Any URL resolving to private/loopback/cloud metadata IP is rejected before TCP handshake.
* **Durable Ledger Integration:** Complete synthesized findings and source links are stored in `TurnRecord` for cross-device synchronization and continuity.