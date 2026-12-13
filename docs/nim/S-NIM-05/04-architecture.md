# S-NIM-05 — Target Architecture Specification

**Programme:** NAV — Initial Manifestation  
**Sprint:** S-NIM-05  
**Document:** 04-architecture.md  

---

## 1. Integrated Personal Context & Memory Runtime Architecture

```text
                            +-------------------+
                            |   USER REQUEST    |
                            +-------------------+
                                      |
                                      v
                   +-------------------------------------+
                   |   api/routes/conversation.py        |
                   |   - Update conversation context     |
                   |   - Append turn to Ledger           |
                   +-------------------------------------+
                                      |
                    +-----------------+-----------------+
                    |                                   |
          (Explicit Memory / Update)          (Conversational Turn / Task)
                    |                                   |
                    v                                   v
         +-----------------------+           +-----------------------+
         | CognitionCapability   |           | CognitionCapability   |
         | _handle_memory()      |           | enrich_prompt_with_   |
         | - Remember            |           | context()             |
         | - Forget              |           +-----------------------+
         | - Update / Supersede  |                      |
         +-----------------------+                      v
                    |                        +-----------------------+
                    v                        | MemoryContext-        |
         +-----------------------+           | Integrator            |
         | MemoryService         |           | build_snapshot()      |
         | - store() / update()  |           +-----------------------+
         | - supersede()         |                      |
         | - forget()            |          +-----------+-----------+
         +-----------------------+          |           |           |
                    |                       v           v           v
                    v                 +----------+ +---------+ +---------+
         +-----------------------+    |Personal  | |Memory   | |Research |
         | SQLiteMemoryRepo      |    |Context   | |Service  | |Investig-|
         | (nav_memory.db)       |    |(Projects,| |(Decis-  | |ation    |
         +-----------------------+    | Goals,   | | ions,   | |Findings |
                                      | Focus)   | | Prefs)  | |         |
                                      +----------+ +---------+ +---------+
                                            \           |           /
                                             \          |          /
                                              v         v         v
                                      +-------------------------------+
                                      | Relevance & Budget Filter     |
                                      | (max_budget_chars = 2500)     |
                                      +-------------------------------+
                                                    |
                                                    v
                                      +-------------------------------+
                                      | ContextualSnapshot            |
                                      | - [Personal Context]          |
                                      | - [Project Continuity]        |
                                      | - [Decisions & Memories]      |
                                      | - [Research References]       |
                                      +-------------------------------+
                                                    |
                                                    v
                                      +-------------------------------+
                                      | AIGateway (Generate / Stream) |
                                      +-------------------------------+
                                                    |
                                                    v
                                      +-------------------------------+
                                      | Response -> Ledger & Client   |
                                      +-------------------------------+

```

---

## 2. Key Architectural Guarantees

1. **No Duplicate Engines:** Reuses `MemoryService`, `DefaultContextManager`, `MemoryContextIntegrator`, and `CognitionCapability`.
2. **Explicit Memory Control:** Memories are only added or modified via explicit user intent or user-approved retention. Unsolicited full-conversation dumps into memory are strictly prevented.
3. **Decision History Preservation:** Superseded decisions retain links to their replacements (`supersedes` / `superseded_by`), preserving historical evolution.
4. **Bounded Prompt Construction:** Token explosion is prevented via strict character/token budgeting and deduplication in `MemoryContextIntegrator`.
5. **Research Separation:** External research evidence is referenced by pointer/summary without duplicating raw research records into `nav_memory.db`.