"""Integration tests for context and memory runtime integration in conversation API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from api.app import create_app
from api.middleware.authentication import DEFAULT_DEV_TOKEN
from core.contracts.ai import AIGateway, AIRequest, AIResponse
from core.contracts.context import CurrentFocus, Project
from core.contracts.memory import MemoryQuery
from runtime.application_container import ApplicationContainer


class MockStreamingAIGateway(AIGateway):
    """Mock AI gateway that records prompt context and yields streamed tokens."""

    def __init__(self) -> None:
        self.recorded_prompts: list[str] = []

    def generate(self, request: AIRequest) -> AIResponse:
        full_prompt = " ".join(m.content for m in request.messages)
        self.recorded_prompts.append(full_prompt)
        return AIResponse(
            content=f"Echo response to: {full_prompt}",
            model_used="mock-model",
            usage={"prompt_tokens": 10, "completion_tokens": 10},
        )

    async def generate_stream(self, request: AIRequest) -> AsyncIterator[str]:
        full_prompt = " ".join(m.content for m in request.messages)
        self.recorded_prompts.append(full_prompt)
        chunks = ["Echo ", "streamed ", "response."]
        for chunk in chunks:
            yield chunk


@pytest.fixture
def test_container(tmp_path: Path) -> ApplicationContainer:
    """Fixture providing an initialized application container with SQLite context store."""
    db_path = tmp_path / "test_nav_memory.db"
    context_db_path = tmp_path / "test_nav_context.db"
    container = ApplicationContainer(
        db_path=db_path, context_db_path=context_db_path, init_ai=False
    )
    mock_ai = MockStreamingAIGateway()
    container.ai_gateway = mock_ai
    container.cognition_capability._gateway = mock_ai
    return container


@pytest.fixture
def client(test_container: ApplicationContainer) -> TestClient:
    """Fixture providing an authenticated test client configured with test container."""
    app = create_app(container=test_container)
    c = TestClient(app)
    c.headers = {"Authorization": f"Bearer {DEFAULT_DEV_TOKEN}"}
    return c


def test_conversation_injects_stored_context(
    client: TestClient, test_container: ApplicationContainer
) -> None:
    """Verify that stored context and user projects are injected into the cognition prompt."""
    store = test_container.context_store
    store.add_project(
        user_id="user_default",
        project=Project(
            project_id="proj-apex",
            name="Project Apex",
            description="Autonomous aerospace telemetry system",
            status="active",
        ),
    )
    store.set_focus(
        user_id="user_default",
        focus=CurrentFocus(
            topic="Aerospace Guidance",
            activity="Refining Kalman filter algorithms",
        ),
    )

    create_resp = client.post("/api/v1/sessions", json={"title": "Context Test"})
    assert create_resp.status_code == 201
    session_id = create_resp.json()["session_id"]

    msg_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "What is my current focus and project?", "stream": False},
    )
    assert msg_resp.status_code == 200

    mock_ai: MockStreamingAIGateway = test_container.ai_gateway  # type: ignore[assignment]
    assert len(mock_ai.recorded_prompts) > 0
    last_prompt = mock_ai.recorded_prompts[-1]

    assert "Current Focus: Aerospace Guidance (Refining Kalman filter algorithms)" in last_prompt
    assert "Active Project: Project Apex - Autonomous aerospace telemetry system" in last_prompt
    assert "What is my current focus and project?" in last_prompt


def test_conversation_remember_command_stores_memory(
    client: TestClient, test_container: ApplicationContainer
) -> None:
    """Verify that explicit remember commands store memories in memory service."""
    create_resp = client.post("/api/v1/sessions", json={"title": "Memory Test"})
    assert create_resp.status_code == 201
    session_id = create_resp.json()["session_id"]

    rem_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Remember that my secret code is 894321", "stream": False},
    )
    assert rem_resp.status_code == 200
    data = rem_resp.json()
    assert "Remembered." in data["content"]

    mem_service = test_container.memory_service
    records = mem_service.retrieve(MemoryQuery(query_text="secret code"))
    assert len(records) > 0
    assert "894321" in records[0].value
