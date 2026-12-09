"""Integration tests for conversational streaming and message endpoints."""
from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.middleware.authentication import DEFAULT_DEV_TOKEN
from core.contracts.ai import AIGateway, AIRequest, AIResponse
from runtime.application_container import ApplicationContainer


class MockStreamingGateway(AIGateway):
    def generate(self, request: AIRequest) -> AIResponse:
        return AIResponse(content="Sync mock response", model_used="mock")

    async def generate_stream(self, request: AIRequest) -> AsyncIterator[str]:
        tokens = ["Hello", " from", " streamed", " AI"]
        for t in tokens:
            yield t


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {DEFAULT_DEV_TOKEN}"}


@pytest.fixture
def test_container(tmp_path) -> ApplicationContainer:
    db = str(tmp_path / "test_conv.db")
    container = ApplicationContainer(db_path=db, init_ai=False)
    container.ai_gateway = MockStreamingGateway()
    return container


@pytest.fixture
def client(test_container: ApplicationContainer) -> TestClient:
    app = create_app(container=test_container)
    return TestClient(app)


def test_conversation_sync_mode(client: TestClient, auth_headers: dict[str, str]) -> None:
    # 1. Create Session
    s_resp = client.post("/api/v1/sessions", json={"title": "Sync Test"}, headers=auth_headers)
    assert s_resp.status_code == 201
    session_id = s_resp.json()["session_id"]

    # 2. Send Sync Message
    msg_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "What is NAV?", "stream": False},
        headers=auth_headers,
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()
    assert data["role"] == "assistant"
    assert data["content"] == "Sync mock response"

    # 3. Retrieve Messages History
    hist_resp = client.get(f"/api/v1/sessions/{session_id}/messages", headers=auth_headers)
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert hist["total"] == 2
    assert hist["messages"][0]["role"] == "user"
    assert hist["messages"][0]["content"] == "What is NAV?"
    assert hist["messages"][1]["role"] == "assistant"
    assert hist["messages"][1]["content"] == "Sync mock response"


def test_conversation_stream_mode(client: TestClient, auth_headers: dict[str, str]) -> None:
    # 1. Create Session
    s_resp = client.post("/api/v1/sessions", json={"title": "Stream Test"}, headers=auth_headers)
    session_id = s_resp.json()["session_id"]

    # 2. Send Stream Message
    stream_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Stream test prompt", "stream": True},
        headers=auth_headers,
    )
    assert stream_resp.status_code == 200
    assert "text/event-stream" in stream_resp.headers["content-type"]

    raw_text = stream_resp.text
    assert "event: start" in raw_text
    assert "event: token" in raw_text
    assert "event: done" in raw_text
    assert "Hello from streamed AI" in raw_text

    # 3. Verify turn was preserved in history
    hist_resp = client.get(f"/api/v1/sessions/{session_id}/messages", headers=auth_headers)
    hist = hist_resp.json()
    assert hist["total"] == 2
    assert hist["messages"][1]["content"] == "Hello from streamed AI"


def test_conversation_unknown_session(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.post(
        "/api/v1/sessions/nonexistent_sess/messages",
        json={"text": "hello", "stream": False},
        headers=auth_headers,
    )
    assert resp.status_code == 404
