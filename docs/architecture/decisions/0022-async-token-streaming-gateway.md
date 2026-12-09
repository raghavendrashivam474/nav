# ADR-0022: Async Token Streaming & Multi-turn Conversation Runtime

## Status
Accepted

## Context
`CognitionCapability` and `AIGateway` were strictly synchronous and single-turn. `ollama_provider.py` hardcoded `"stream": False`. Conversational history was not persisted across turns, causing the LLM to lose context.

## Decision
1. Extend `AIGateway` with `generate_stream(prompt, context) -> AsyncIterator[str]`.
2. Add streaming support to `OllamaProvider` using `httpx.AsyncClient` streaming NDJSON lines.
3. Introduce a sliding-window `ConversationHistory` buffer in the runtime that tracks multi-turn exchanges with token-budget truncation.
4. Expose token streams to manifestation clients via **Server-Sent Events (SSE)** (`/api/v1/interact/stream`).

## Consequences
- **Positive**: Near-instant Time-to-First-Token (<200ms); fluid, natural conversational experience; robust multi-turn context retention.
- **Negative**: Requires async orchestration in cognition pipelines.
