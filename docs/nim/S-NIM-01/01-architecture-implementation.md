# S-NIM-01: Architecture & Runtime Implementation

## 1. System Overview
Sprint S-NIM-01 transitions NAV from an internal evaluation framework into a production-grade headless operating application.

```text
+----------------------------------------------------------------------------------+
| Presentation Layer (Epic 4)                                                      |
| +----------------------------------------+ +--------------------------------+    |
| | React 19 + TypeScript + Vite + Tailwind| | Tauri v2 Desktop Shell         |    |
| | - Session Switcher & Status Bar        | | (src-tauri: Cargo + Window)    |    |
| | - SSE Token Stream Renderer            | | Zero Cognitive / Auth Logic    |    |
| +-------------------+--------------------+ +---------------+----------------+    |
+-----------------------|--------------------------------------|-------------------+
                        | HTTP / Server-Sent Events (SSE)      |
+-----------------------v--------------------------------------v-------------------+
| Headless Runtime Boundary (Epic 1 & 2)                                           |
| +--------------------------------------------------------------------------+     |
| | FastAPI Application Container (runtime/application_container.py)         |     |
| | - Trust Boundary Middleware (Reject _* parameters, sanitize keys)        |     |
| | - Bearer Session Authentication (api/middleware/authentication.py)       |     |
| | - Strict Pydantic Schemas (extra="forbid")                               |     |
| | - Health (/health) & Session Management (/api/v1/sessions)               |     |
| | - Bounded Sliding-Window Conversation Buffer (ConversationBuffer)        |     |
| | - SSE Streaming Route (POST /api/v1/sessions/{id}/messages)              |     |
| +----------------------------------------+---------------------------------+     |
+--------------------------------------------|-------------------------------------+
                                             | Internal Dispatch
+--------------------------------------------v-------------------------------------+
| Cognition, Context & Memory Systems (Epic 3)                                     |
| +----------------------------------------+ +--------------------------------+    |
| | SQLiteContextStore (data/nav_context)  | | Cognition Capability (v0.3.0)  |    |
| | - User, Session, Conversation Context  | | - Prompt Context Enrichment    |    |
| | - Projects, Goals, Current Focus       | | - Async Stream AI Gateway      |    |
| | - Multi-User/Session Isolation         | | - Explicit Memory Automation   |    |
| +-------------------+--------------------+ +---------------+----------------+    |
|                     +-----------------------+---------------+                    |
|                                             v                                    |
|                   MemoryService & SQLiteMemoryRepository (data/nav_memory)       |
+----------------------------------------------------------------------------------+
```

## 2. Component Directory
- `api/app.py`: FastAPI factory with lifecycle handlers and CORS / trust boundary middleware.
- `runtime/application_container.py`: Dependency injection container providing unified access to security, context, memory, cognition, and AI gateway.
- `runtime/conversation_buffer.py`: Bounded sliding-window history buffer with turn count and token budgeting.
- `runtime/session_manager.py`: In-memory session tracking with context store synchronization.