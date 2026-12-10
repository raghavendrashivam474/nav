"""Verification suite for S-NIM-03 Security, Reliability, and Provenance.
Covers ADR-0021 and ADR-0026 trust boundaries:
1. Token rejection for unauthenticated requests
2. Tampered/forged Bearer token rejection
3. Pairing challenge expiration and single-use enforcement
4. Instant revocation of active device tokens
5. Device provenance in turn ledger and isolation
"""
from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.dependencies import get_container
from core.contracts.device import DeviceStatus
from runtime.application_container import ApplicationContainer


@pytest.fixture
def test_container(tmp_path: Path) -> Generator[ApplicationContainer, None, None]:
    """Isolated container with dedicated temporary databases."""
    container = ApplicationContainer(
        db_path=tmp_path / "sec_mem.db",
        context_db_path=tmp_path / "sec_ctx.db",
        device_db_path=tmp_path / "sec_dev.db",
        init_ai=False,
    )
    yield container


@pytest.fixture
def client(test_container: ApplicationContainer) -> Generator[TestClient, None, None]:
    """Configured TestClient with container overrides."""
    app = create_app(container=test_container)
    app.dependency_overrides[get_container] = lambda: test_container
    with TestClient(app) as test_client:
        yield test_client


def test_unauthenticated_access_rejection(client: TestClient) -> None:
    """Assert all protected routes return 401 when no Authorization header is supplied."""
    endpoints = [
        ("GET", "/api/v1/sessions"),
        ("POST", "/api/v1/sessions"),
        ("GET", "/api/v1/devices"),
        ("GET", "/api/v1/sync/deltas"),
        ("POST", "/api/v1/sync/batch"),
        ("POST", "/api/v1/voice/transcribe"),
        ("POST", "/api/v1/voice/synthesize"),
        ("POST", "/api/v1/voice/interact"),
    ]

    for method, path in endpoints:
        if method == "GET":
            resp = client.get(path)
        else:
            resp = client.post(path, json={})
        assert resp.status_code == 401, f"Expected 401 for {method} {path}, got {resp.status_code}"


def test_forged_and_tampered_token_rejection(client: TestClient) -> None:
    """Assert forged or tampered Bearer tokens receive HTTP 401 or 403."""
    forged_tokens = [
        "Bearer invalid-token-string",
        "Bearer nav_tok_0000000000000000000000000000000000000000000",
        "Bearer null",
        "Bearer ",
        "Basic dXNlcjpwYXNz",
    ]

    for auth in forged_tokens:
        resp = client.get("/api/v1/sessions", headers={"Authorization": auth})
        assert resp.status_code in (401, 403), f"Forged token rejected, got {resp.status_code}"


def test_pairing_challenge_expiration_and_single_use(
    client: TestClient,
    test_container: ApplicationContainer,
) -> None:
    """Assert pairing challenges expire and cannot be claimed twice."""
    root_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # 1. Create a valid challenge
    chal_resp = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 30},
        headers=root_headers,
    )
    assert chal_resp.status_code == 201
    code_expired = chal_resp.json()["challenge_code"]

    # Backdate expiration time directly in DB to test expiration behavior
    past_iso = (datetime.now(timezone.utc) - timedelta(seconds=60)).isoformat()
    with test_container.device_service._repo._get_connection() as conn:
        conn.execute(
            "UPDATE pairing_challenges SET expires_at = ? WHERE challenge_code = ?",
            (past_iso, code_expired),
        )
        conn.commit()

    # Claiming expired code should fail
    claim_resp = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": code_expired,
            "device_name": "Late Device",
            "device_type": "desktop",
        },
    )
    assert claim_resp.status_code == 400
    assert "expired" in claim_resp.json()["detail"].lower()

    # 2. Test single-use enforcement
    chal_resp2 = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=root_headers,
    )
    assert chal_resp2.status_code == 201
    code_valid = chal_resp2.json()["challenge_code"]

    # First claim succeeds
    claim_1 = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": code_valid,
            "device_name": "Valid Device",
            "device_type": "desktop",
        },
    )
    assert claim_1.status_code == 201
    dev_id = claim_1.json()["device_id"]
    assert dev_id.startswith("dev_des_")

    # Second claim with same code fails
    claim_2 = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": code_valid,
            "device_name": "Replay Device",
            "device_type": "desktop",
        },
    )
    assert claim_2.status_code == 400
    assert "already been used" in claim_2.json()["detail"].lower()


def test_instant_revocation_enforcement(client: TestClient) -> None:
    """Assert revoking a device instantly cuts off API access."""
    root_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # Pair device
    chal = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=root_headers,
    ).json()

    claim = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": chal["challenge_code"],
            "device_name": "Desktop Workstation",
            "device_type": "desktop",
        },
    ).json()

    dev_token = claim["token"]
    dev_id = claim["device_id"]
    dev_headers = {"Authorization": f"Bearer {dev_token}"}

    # Verify active access
    resp = client.get("/api/v1/sessions", headers=dev_headers)
    assert resp.status_code == 200

    # Revoke device via admin/root
    revoke_resp = client.post(
        f"/api/v1/devices/{dev_id}/revoke",
        headers=root_headers,
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["status"] == DeviceStatus.REVOKED.value

    # Verify device immediately receives 403 Forbidden
    resp_after = client.get("/api/v1/sessions", headers=dev_headers)
    assert resp_after.status_code == 403


def test_device_provenance_and_ledger_isolation(
    client: TestClient,
    test_container: ApplicationContainer,
) -> None:
    """Assert device turn attribution is recorded accurately in SQLite ledger."""
    root_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # Pair Device A (Desktop)
    code_a = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=root_headers,
    ).json()["challenge_code"]
    dev_a = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code_a, "device_name": "DevA", "device_type": "desktop"},
    ).json()

    # Pair Device B (Android)
    code_b = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=root_headers,
    ).json()["challenge_code"]
    dev_b = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code_b, "device_name": "DevB", "device_type": "android"},
    ).json()

    # Create shared session
    sess_id = client.post(
        "/api/v1/sessions",
        headers={"Authorization": f"Bearer {dev_a['token']}"},
    ).json()["session_id"]

    # Device A posts turn
    client.post(
        f"/api/v1/sessions/{sess_id}/messages",
        headers={"Authorization": f"Bearer {dev_a['token']}"},
        json={"text": "Message from DevA", "stream": False},
    )

    # Device B posts turn
    client.post(
        f"/api/v1/sessions/{sess_id}/messages",
        headers={"Authorization": f"Bearer {dev_b['token']}"},
        json={"text": "Message from DevB", "stream": False},
    )

    # Query durable SQLite ledger directly
    turns = test_container.ledger_repo.get_turns(sess_id)
    user_turns = [t for t in turns if t.role == "user"]
    assert len(user_turns) == 2

    assert user_turns[0].content == "Message from DevA"
    assert user_turns[0].device_id == dev_a["device_id"]

    assert user_turns[1].content == "Message from DevB"
    assert user_turns[1].device_id == dev_b["device_id"]
