"""Adversarial security regression tests for API boundary."""

from __future__ import annotations

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

from api.app import create_app
from api.middleware.authentication import get_current_user_token
from api.schemas.conversation import MessageRequest
from runtime.application_container import ApplicationContainer

# Dummy secure router for auth testing
dummy_router = APIRouter(tags=["TestSecure"])


@dummy_router.post("/test-secure-endpoint")
def protected_route(
    req: MessageRequest,
    token: str = Depends(get_current_user_token),
) -> dict:
    return {"status": "ok", "echo": req.text}


@pytest.fixture
def secure_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("NAV_API_TOKEN", "test-secret-token-xyz")
    db = str(tmp_path / "sec_test.db")
    container = ApplicationContainer(db_path=db, init_ai=False)
    app = create_app(container=container)
    app.include_router(dummy_router)
    return TestClient(app)


def test_unauthenticated_request_rejected(secure_client: TestClient) -> None:
    resp = secure_client.post("/test-secure-endpoint", json={"text": "hello"})
    assert resp.status_code == 401


def test_invalid_bearer_token_rejected(secure_client: TestClient) -> None:
    resp = secure_client.post(
        "/test-secure-endpoint",
        json={"text": "hello"},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert resp.status_code == 403


def test_valid_bearer_token_accepted(secure_client: TestClient) -> None:
    resp = secure_client.post(
        "/test-secure-endpoint",
        json={"text": "hello"},
        headers={"Authorization": "Bearer test-secret-token-xyz"},
    )
    assert resp.status_code == 200
    assert resp.json()["echo"] == "hello"


def test_internal_actor_injection_rejected(secure_client: TestClient) -> None:
    """Attacker attempts to inject `_actor` in payload."""
    resp = secure_client.post(
        "/test-secure-endpoint",
        json={"text": "hello", "_actor": {"actor_type": "system", "trust_level": 100}},
        headers={"Authorization": "Bearer test-secret-token-xyz"},
    )
    # Blocked by SecurityBoundaryMiddleware (422) or Pydantic extra='forbid'
    assert resp.status_code == 422


def test_internal_security_approved_injection_rejected(secure_client: TestClient) -> None:
    """Attacker attempts to inject `_security_approved`."""
    resp = secure_client.post(
        "/test-secure-endpoint",
        json={"text": "format drive", "_security_approved": True},
        headers={"Authorization": "Bearer test-secret-token-xyz"},
    )
    assert resp.status_code == 422
