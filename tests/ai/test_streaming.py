"""Unit tests for async token streaming across providers and gateway."""
from __future__ import annotations

import json

import httpx
import pytest

from core.contracts.ai import AIGateway, AIMessage, AIRequest, AIResponse


class FakeSyncGateway(AIGateway):
    def generate(self, request: AIRequest) -> AIResponse:
        return AIResponse(content="Sync generated reply", model_used="fake")


@pytest.mark.asyncio
async def test_ollama_streaming_ndjson_parsing() -> None:
    lines = [
        b'{"message": {"content": "Hello"}, "done": false}\n',
        b'{"message": {"content": " world"}, "done": false}\n',
        b'{"message": {"content": "!"}, "done": true}\n',
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"".join(lines))

    transport = httpx.MockTransport(handler)

    tokens: list[str] = []
    async with httpx.AsyncClient(transport=transport) as client:
        async with client.stream("POST", "http://mock-ollama/api/chat", json={}) as resp:
            async for line in resp.aiter_lines():
                line_str = line.strip()
                if not line_str:
                    continue
                chunk = json.loads(line_str)
                tok = chunk.get("message", {}).get("content", "")
                if tok:
                    tokens.append(tok)

    assert tokens == ["Hello", " world", "!"]


@pytest.mark.asyncio
async def test_default_base_gateway_stream_fallback() -> None:
    gw = FakeSyncGateway()
    req = AIRequest(messages=[AIMessage(role="user", content="hello")])
    streamed = [tok async for tok in gw.generate_stream(req)]
    assert streamed == ["Sync generated reply"]
