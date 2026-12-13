"""API integration tests for Research runtime integration in conversation and voice."""

from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.middleware.authentication import DEFAULT_DEV_TOKEN
from capabilities.research.extraction import EvidenceExtractor
from capabilities.research.retrieval import MockRetriever
from capabilities.research.synthesis import EvidenceSynthesizer
from core.contracts.ai import AIGateway, AIRequest, AIResponse
from interfaces.voice.stt.mock_stt import MockSTT
from interfaces.voice.tts.mock_tts import MockTTS
from runtime.application_container import ApplicationContainer


class MockResearchGateway(AIGateway):
    """Deterministic mock gateway for conversational and research LLM tasks."""

    def generate(self, request: AIRequest) -> AIResponse:
        user_content = ""
        for m in request.messages:
            if m.role == "user":
                user_content += m.content

        task_type = request.options.get("routing", {}).get("task_type", "")

        # Extractor call
        if task_type == "research_extraction" or "Analyze the technical text below" in user_content:
            return AIResponse(
                content=json.dumps(
                    [
                        {
                            "claim": "Solid-state electrolyte achieves 10x conductivity.",
                            "excerpt": "10x conductivity demonstrated in trials.",
                            "relevance": "high",
                        }
                    ]
                ),
                model_used="mock-research",
            )

        # Synthesizer call
        if task_type == "research_synthesis" or "You are a scientific synthesizer" in user_content:
            return AIResponse(
                content=json.dumps(
                    {
                        "supported_findings": [
                            {
                                "statement": "Solid-state electrolytes offer significant conductivity gains.",
                                "evidence_ids": [],
                                "notes": "Consistent experimental measurements",
                            }
                        ],
                        "conflicting_evidence": [],
                        "uncertainties": [
                            {
                                "statement": "Scalability to mass production remains unproven.",
                                "evidence_ids": [],
                                "notes": "Needs pilot line evaluation",
                            }
                        ],
                        "open_questions": ["What is the degradation rate over 1000 cycles?"],
                    }
                ),
                model_used="mock-research",
            )

        # Default conversational answer
        return AIResponse(content="Standard direct response from gateway.", model_used="mock")

    async def generate_stream(self, request: AIRequest) -> AsyncIterator[str]:
        for token in ["Direct", " conversational", " stream"]:
            yield token


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {DEFAULT_DEV_TOKEN}"}


@pytest.fixture
def test_container(tmp_path) -> ApplicationContainer:
    db = str(tmp_path / "test_research_conv.db")
    container = ApplicationContainer(db_path=db, init_ai=False)
    mock_gw = MockResearchGateway()
    mock_retriever = MockRetriever()
    container.ai_gateway = mock_gw
    container.cognition_capability._ai_gateway = mock_gw
    container.research_service.retriever = mock_retriever
    container.research_service.synthesizer = EvidenceSynthesizer(mock_gw)
    container.research_service.extractor = EvidenceExtractor(mock_gw)
    container.stt_provider = MockSTT(transcript="Please research quantum computing breakthroughs")
    container.tts_provider = MockTTS()
    return container


@pytest.fixture
def client(test_container: ApplicationContainer) -> TestClient:
    app = create_app(container=test_container)
    return TestClient(app)


def test_direct_conversation_bypasses_research(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    s_resp = client.post("/api/v1/sessions", json={"title": "Direct Test"}, headers=auth_headers)
    session_id = s_resp.json()["session_id"]

    msg_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Hello, how are you today?", "stream": False},
        headers=auth_headers,
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()
    assert data["role"] == "assistant"
    assert "Standard direct response" in data["content"]


def test_clarification_on_underspecified_command(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    s_resp = client.post("/api/v1/sessions", json={"title": "Clarify Test"}, headers=auth_headers)
    session_id = s_resp.json()["session_id"]

    msg_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "research", "stream": False},
        headers=auth_headers,
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()
    assert "What specific question or topic would you like me to research?" in data["content"]


def test_research_sync_turn(
    client: TestClient,
    auth_headers: dict[str, str],
    test_container: ApplicationContainer,
) -> None:
    s_resp = client.post("/api/v1/sessions", json={"title": "Research Sync"}, headers=auth_headers)
    session_id = s_resp.json()["session_id"]

    msg_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Please research solid-state electrolyte conductivity", "stream": False},
        headers=auth_headers,
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()
    assert data["role"] == "assistant"
    assert "**Key Findings:**" in data["content"]
    assert "Solid-state electrolytes offer significant conductivity gains" in data["content"]
    assert "**Sources:**" in data["content"]

    # Verify session ledger recorded both turns
    hist_resp = client.get(f"/api/v1/sessions/{session_id}/messages", headers=auth_headers)
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert hist["total"] == 2
    assert hist["messages"][0]["role"] == "user"
    assert hist["messages"][1]["role"] == "assistant"


def test_research_stream_mode_emits_progress_and_done(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    s_resp = client.post(
        "/api/v1/sessions", json={"title": "Research Stream"}, headers=auth_headers
    )
    session_id = s_resp.json()["session_id"]

    stream_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={
            "text": "Can you investigate recent developments in quantum annealing?",
            "stream": True,
        },
        headers=auth_headers,
    )
    assert stream_resp.status_code == 200
    raw_text = stream_resp.text
    assert "event: start" in raw_text
    assert "event: progress" in raw_text
    assert "event: token" in raw_text
    assert "event: done" in raw_text
    assert "discovery" in raw_text
    assert "synthesis" in raw_text


def test_voice_interact_routes_research_question(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    audio_b64 = base64.b64encode(b"\x00\x00" * 8000).decode("ascii")

    resp = client.post(
        "/api/v1/voice/interact",
        json={
            "audio_base64": audio_b64,
            "sample_rate": 16000,
            "channels": 1,
            "synthesize_response": True,
            "synthesize_reply": True,
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"]
    assert "Please research quantum computing breakthroughs" in data["transcript"]
    assert "**Key Findings:**" in data["response_text"]
    assert data["audio_base64"] is not None
