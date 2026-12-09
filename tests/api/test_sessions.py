"""Integration tests for session lifecycle endpoints."""
import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.middleware.authentication import DEFAULT_DEV_TOKEN


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {DEFAULT_DEV_TOKEN}"}


def test_session_lifecycle(client: TestClient, auth_headers: dict[str, str]) -> None:
    # 1. Create a new session
    resp = client.post(
        "/api/v1/sessions",
        json={"title": "Test Session"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "session_id" in data
    assert data["title"] == "Test Session"
    assert data["status"] == "active"
    assert data["turns_count"] == 0
    session_id = data["session_id"]

    # 2. Retrieve session by ID
    get_resp = client.get(f"/api/v1/sessions/{session_id}", headers=auth_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["session_id"] == session_id

    # 3. List sessions
    list_resp = client.get("/api/v1/sessions", headers=auth_headers)
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert len(list_data["sessions"]) >= 1
    assert any(s["session_id"] == session_id for s in list_data["sessions"])

    # 4. Delete session
    del_resp = client.delete(f"/api/v1/sessions/{session_id}", headers=auth_headers)
    assert del_resp.status_code == 204

    # 5. Confirm deletion
    not_found_resp = client.get(f"/api/v1/sessions/{session_id}", headers=auth_headers)
    assert not_found_resp.status_code == 404


def test_session_requires_auth(client: TestClient) -> None:
    resp = client.post("/api/v1/sessions", json={"title": "Unauthenticated"})
    assert resp.status_code == 401


def test_session_creation_forbidden_extra_param(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    # Security Boundary middleware blocks underscore params
    resp = client.post(
        "/api/v1/sessions",
        json={"title": "Test", "_actor": "admin"},
        headers=auth_headers,
    )
    assert resp.status_code == 422
