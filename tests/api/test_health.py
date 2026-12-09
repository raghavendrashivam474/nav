"""Tests for GET /health endpoint."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from runtime.application_container import ApplicationContainer


@pytest.fixture
def client(tmp_path) -> TestClient:
    db = str(tmp_path / "test_nav.db")
    container = ApplicationContainer(db_path=db, init_ai=False)
    app = create_app(container=container)
    return TestClient(app)


def test_health_endpoint_success(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["version"] == "0.1.0"
    assert "cognition" in data["capabilities"]
    assert "security_service" in data


def test_health_does_not_leak_secrets(client: TestClient) -> None:
    resp = client.get("/health")
    raw_text = resp.text
    assert "NAV_OPENAI_API_KEY" not in raw_text
    assert "password" not in raw_text.lower()
    assert "secret" not in raw_text.lower()
