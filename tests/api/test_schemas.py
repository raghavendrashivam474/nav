"""Tests for API request and response schemas (extra='forbid')."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from api.schemas.conversation import MessageRequest
from api.schemas.session import CreateSessionRequest, SessionResponse


def test_create_session_request_valid() -> None:
    req = CreateSessionRequest(user_id="user_123", title="My Session")
    assert req.user_id == "user_123"
    assert req.title == "My Session"


def test_create_session_request_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        CreateSessionRequest.model_validate({"user_id": "u1", "extra_field": "disallowed"})


def test_create_session_request_forbids_underscore_fields() -> None:
    with pytest.raises(ValidationError):
        CreateSessionRequest.model_validate({"user_id": "u1", "_actor": "admin"})


def test_message_request_valid() -> None:
    req = MessageRequest(text="Hello NAV", stream=True)
    assert req.text == "Hello NAV"
    assert req.stream is True


def test_message_request_empty_text_rejected() -> None:
    with pytest.raises(ValidationError):
        MessageRequest(text="")


def test_message_request_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        MessageRequest.model_validate({"text": "Hello", "_security_approved": True})


def test_session_response_serialization() -> None:
    now = datetime.now(timezone.utc)
    resp = SessionResponse(
        session_id="s_123",
        user_id="u_456",
        title="Session",
        status="active",
        created_at=now,
        last_activity_at=now,
        turns_count=0,
    )
    data = resp.model_dump()
    assert data["session_id"] == "s_123"
