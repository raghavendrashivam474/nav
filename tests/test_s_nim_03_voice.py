"""
Sprint S-NIM-03 Epic 4: Voice Integration Verification Test Suite.
Verifies STT transcription, TTS synthesis, push-to-talk voice interaction,
session continuity, and durable ledger persistence.
"""

from __future__ import annotations

import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.dependencies import get_container
from interfaces.voice.stt.mock_stt import MockSTT
from interfaces.voice.tts.mock_tts import MockTTS
from runtime.application_container import ApplicationContainer


@pytest.fixture
def voice_test_env(tmp_path: Path):
    """Hermetic test container with deterministic Mock STT and TTS providers."""
    mock_stt = MockSTT(transcript="Hello NAV, what is our scheduled agenda today?")
    mock_tts = MockTTS()

    container = ApplicationContainer(
        db_path=tmp_path / "mem.db",
        context_db_path=tmp_path / "ctx.db",
        device_db_path=tmp_path / "dev.db",
        ledger_db_path=tmp_path / "voice_ledger.db",
        sync_db_path=tmp_path / "voice_sync.db",
        init_ai=False,
        stt_provider=mock_stt,
        tts_provider=mock_tts,
    )

    app = create_app(container)
    app.dependency_overrides[get_container] = lambda: container
    client = TestClient(app)

    # 1. Pair test device
    dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}
    challenge_resp = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    )
    assert challenge_resp.status_code == 201, challenge_resp.text
    code = challenge_resp.json()["challenge_code"]

    claim_resp = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": code,
            "device_name": "Voice-Desktop-Client",
            "device_type": "desktop",
        },
    )
    assert claim_resp.status_code == 201, claim_resp.text
    claim_data = claim_resp.json()
    token = claim_data["token"]
    device_id = claim_data["device_id"]

    yield {
        "container": container,
        "client": client,
        "api_key": token,
        "device_id": device_id,
        "stt": mock_stt,
        "tts": mock_tts,
    }


def test_voice_transcription_endpoint(voice_test_env):
    """Test standalone speech-to-text audio transcription."""
    client = voice_test_env["client"]
    api_key = voice_test_env["api_key"]

    fake_pcm_audio = b"\x00\x01\x00\x02" * 1000
    audio_b64 = base64.b64encode(fake_pcm_audio).decode("utf-8")

    response = client.post(
        "/api/v1/voice/transcribe",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "audio_base64": audio_b64,
            "sample_rate": 16000,
            "channels": 1,
            "format": "raw_pcm",
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["text"] == "Hello NAV, what is our scheduled agenda today?"
    assert data["transcript"] == "Hello NAV, what is our scheduled agenda today?"
    assert data["provider"] == "mock"


def test_voice_synthesis_endpoint(voice_test_env):
    """Test standalone text-to-speech audio synthesis."""
    client = voice_test_env["client"]
    api_key = voice_test_env["api_key"]

    response = client.post(
        "/api/v1/voice/synthesize",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "text": "System systems operational and ready.",
            "sample_rate": 16000,
            "voice": "default",
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["provider"] == "mock"
    assert "audio_base64" in data
    decoded_audio = base64.b64decode(data["audio_base64"])
    assert decoded_audio == b"System systems operational and ready."


def test_voice_interaction_end_to_end(voice_test_env):
    """Test full push-to-talk voice turn: audio in -> transcript -> cognition -> audio out."""
    client = voice_test_env["client"]
    api_key = voice_test_env["api_key"]
    device_id = voice_test_env["device_id"]

    fake_pcm_audio = b"\x10\x20\x30\x40" * 500
    audio_b64 = base64.b64encode(fake_pcm_audio).decode("utf-8")

    # Step 1: Push-to-talk voice turn without initial session
    response = client.post(
        "/api/v1/voice/interact",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "audio_base64": audio_b64,
            "synthesize_response": True,
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["transcript"] == "Hello NAV, what is our scheduled agenda today?"
    assert len(data["response_text"]) > 0
    assert data["audio_base64"] is not None
    assert data["session_id"] is not None
    session_id = data["session_id"]

    # Step 2: Verify messages are preserved in the session ledger
    get_msgs_resp = client.get(
        f"/api/v1/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert get_msgs_resp.status_code == 200
    messages_payload = get_msgs_resp.json()
    assert messages_payload["total"] == 2
    messages = messages_payload["messages"]
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello NAV, what is our scheduled agenda today?"
    assert messages[0]["device_id"] == device_id
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == data["response_text"]


def test_voice_interaction_unauthenticated_rejected(voice_test_env):
    """Ensure unauthenticated voice requests receive 401."""
    client = voice_test_env["client"]

    response = client.post(
        "/api/v1/voice/transcribe",
        json={"audio_base64": "AAAA"},
    )
    assert response.status_code == 401


def test_voice_multi_turn_continuity(voice_test_env):
    """Ensure multiple voice turns accumulate in the same session."""
    client = voice_test_env["client"]
    api_key = voice_test_env["api_key"]
    stt = voice_test_env["stt"]

    # Turn 1
    stt._transcript = "Turn 1: Record note A"
    resp1 = client.post(
        "/api/v1/voice/interact",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"audio_base64": "AAAA"},
    )
    assert resp1.status_code == 200
    session_id = resp1.json()["session_id"]

    # Turn 2 in same session
    stt._transcript = "Turn 2: Record note B"
    resp2 = client.post(
        "/api/v1/voice/interact",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"audio_base64": "AAAA", "session_id": session_id},
    )
    assert resp2.status_code == 200
    assert resp2.json()["session_id"] == session_id

    # Verify history
    msgs_payload = client.get(
        f"/api/v1/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {api_key}"},
    ).json()
    assert msgs_payload["total"] == 4
    msgs = msgs_payload["messages"]
    assert len(msgs) == 4
    assert msgs[0]["content"] == "Turn 1: Record note A"
    assert msgs[2]["content"] == "Turn 2: Record note B"
