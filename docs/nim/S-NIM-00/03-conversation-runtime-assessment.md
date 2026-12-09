# 03 — Conversational Runtime Feasibility Assessment

## 1. Executive Summary

This document evaluates the existing conversational execution path in NAV `v2.9` and identifies the concrete engineering foundations and integration gaps required to support natural, responsive, and persistent multi-turn conversations across Desktop and Web clients.

---

## 2. Existing Conversational Pipeline Analysis

### 2.1 Active Execution Path

In NAV `v2.9`, conversational requests flow through the following chain:

```text
User Input (Text or Voice)
       │
       ▼
InteractionLayer.process_input()   (interfaces/interaction/interaction_layer.py)
       │  [CommandInterpreter classifies utterance as UserAction.SEND_MESSAGE]
       ▼
Orchestrator.route_request("cognition", Request(payload={"prompt": text}))
       │  [core/orchestration/orchestrator.py: Sx1 Security Authorization]
       ▼
CognitionCapability.invoke()        (capabilities/cognition/cognition.py)
       │
       ├─► [Explicit Memory Check: "remember [that]...", "forget [that]..."]
       │   └── Directly calls MemoryCapabilityInterface (nav_memory.db)
       │
       ├─► [Context Enrichment: _enrich_with_memories()]
       │   └── Queries top 5 memory records matching prompt prefix
       │
       ▼
DefaultAIGateway.generate(AIRequest) (ai/gateway/default_gateway.py)
       │  [ModelRouter selects provider based on privacy/cost/locality]
       ▼
AIProvider.complete(AIRequest)      (ai/providers/ollama_provider.py or openai_provider.py)
       │  [Synchronous, non-streaming HTTP POST via httpx]
       ▼
Response(data={"reply": text, "model": model, "usage": usage})
```

---

## 3. Detailed Component Feasibility & Gaps

### 3.1 Multi-Turn Conversation History

#### Current State
- `CognitionCapability._ai_response()` constructs `AIRequest(messages=[AIMessage(role="user", content=enriched_prompt)])`.
- **Critical Finding:** Only the immediate prompt (prepended with retrieved memories) is sent to the LLM. Prior conversation turns are not included in the prompt context.
- `core/context/store.py` defines `ConversationContext(conversation_id, turns_count, history_summary)`, but `CognitionCapability` does not interact with `ContextStore` or `ContextManager`.

#### Manifestation Requirement
- A persistent multi-turn message buffer (`list[AIMessage]`) is required per conversation session.
- The runtime must manage sliding-window history assembly with token budget allocation.

---

### 3.2 Streaming Token Delivery (SSE / WebSocket)

#### Current State
- `core/contracts/ai.py` defines `AIGateway.generate(request: AIRequest) -> AIResponse`. It has no streaming method.
- `ai/providers/ollama_provider.py` explicitly hardcodes `"stream": False` in its payload.
- `ai/providers/openai_provider.py` calls synchronous `client.post()` and parses the entire response JSON.
- All calls are synchronous and blocking. The UI must wait for full completion before rendering text or initiating TTS.

#### Manifestation Requirement
- Responsive desktop and web UIs require incremental token streaming via Server-Sent Events (SSE) or WebSockets.
- `AIGateway` should be extended (via additive interface `StreamingAIGateway` or an optional stream generator method on `AIGateway`) without breaking existing batch callers.

---

### 3.3 Cancellation & Interruption

#### Current State
- Because `complete()` uses synchronous HTTP requests without cancellation hooks, an in-flight LLM generation cannot be cancelled or aborted midway by the user.

#### Manifestation Requirement
- The runtime must accept cancellation signals (e.g., user pressing "Stop" or barge-in speech) and propagate an abort signal to the HTTP client session.

---

### 3.4 Session Isolation & Concurrency

#### Current State
- `InteractionLayer` maintains a single in-memory `InteractionSession` (`self._session`).
- There is no concept of concurrent client sessions or distinct user profiles communicating simultaneously.

#### Manifestation Requirement
- The Application API must manage a `SessionManager` mapping distinct `session_id` tokens to isolated conversation states and active request contexts.

---

### 3.5 Epistemic Grounding & Memory Integration

#### Current State
- `CognitionCapability` automatically checks for `"remember"` and `"forget"` prefixes and saves to `MemoryCapability`.
- Memory search retrieves up to 5 records and prepends them under `[Relevant memories from previous conversations]`.

#### Manifestation Assessment
- Reusable as-is for explicit memory commands.
- Context assembly should be expanded to incorporate personal context (`Project`, `Goal`, `CurrentFocus` from `PersonalContext`) alongside episodic memory.

---

## 4. Architectural Requirements for S-NIM-01

1. **No Logic in Frontend Clients:**
   - Both Web and Desktop clients are strictly presentation renderers.
   - All session handling, prompt formatting, context assembly, capability routing, and memory retrieval reside in the NAV application runtime backend.
2. **Additive Streaming Contract:**
   - Introduce an additive streaming contract (e.g., `generate_stream(request: AIRequest) -> Iterator[str]` or `AsyncIterator[str]`) on the AI gateway plane without altering the frozen `AIGateway.generate()` signature.
3. **Session & Turn Storage:**
   - Implement conversation turn persistence (e.g., in SQLite or integrated into `nav_memory.db`) so client reloads restore active chat history seamlessly.