"""Unit and integration tests for Epic 2: Device Identity, Pairing, and Revocation."""
from __future__ import annotations

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from api.app import create_app
from api.dependencies import get_container
from core.contracts.device import DeviceStatus, DeviceType
from core.device.service import DeviceService
from core.device.sqlite_device_repo import SQLiteDeviceRepository
from runtime.application_container import ApplicationContainer


@pytest.fixture
def temp_device_repo(tmp_path: Path) -> SQLiteDeviceRepository:
    db_path = tmp_path / "test_devices.db"
    return SQLiteDeviceRepository(db_path=db_path)


def test_device_pairing_and_lifecycle(temp_device_repo: SQLiteDeviceRepository) -> None:
    service = DeviceService(repository=temp_device_repo)

    # 1. Create challenge
    challenge = service.create_pairing_challenge(user_id="user_alice", expiry_seconds=60)
    assert len(challenge.challenge_code) == 8
    assert not challenge.used

    # 2. Claim challenge
    record, raw_token = service.claim_pairing_challenge(
        challenge_code=challenge.challenge_code,
        device_name="Alice Laptop",
        device_type=DeviceType.DESKTOP,
    )
    assert record.device_id.startswith("dev_des_")
    assert record.user_id == "user_alice"
    assert record.status == DeviceStatus.ACTIVE
    assert raw_token.startswith("nav_tok_")

    # 3. Second claim must fail (single-use)
    with pytest.raises(ValueError, match="already been used"):
        service.claim_pairing_challenge(
            challenge_code=challenge.challenge_code,
            device_name="Impostor",
            device_type=DeviceType.ANDROID,
        )

    # 4. Authenticate token
    principal = service.authenticate_token(raw_token)
    assert principal is not None
    assert principal.user_id == "user_alice"
    assert principal.device_id == record.device_id

    # 5. Revocation
    revoked = service.revoke_device(record.device_id)
    assert revoked is True

    # 6. Authenticate after revocation must fail
    principal_after = service.authenticate_token(raw_token)
    assert principal_after is None


def test_device_api_endpoints(tmp_path: Path) -> None:
    container = ApplicationContainer(
        db_path=tmp_path / "mem.db",
        context_db_path=tmp_path / "ctx.db",
        device_db_path=tmp_path / "dev.db",
        init_ai=False,
    )
    try:
        app = create_app(container=container)
        app.dependency_overrides[get_container] = lambda: container
        client = TestClient(app)

        dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}

        # 1. Create pairing challenge
        resp = client.post(
            "/api/v1/devices/pairing/challenge",
            json={"expiry_seconds": 300},
            headers=dev_headers,
        )
        assert resp.status_code == 201
        challenge_code = resp.json()["challenge_code"]

        # 2. Claim pairing from unauthenticated client
        claim_resp = client.post(
            "/api/v1/devices/pairing/claim",
            json={
                "challenge_code": challenge_code,
                "device_name": "Pixel 9 Pro",
                "device_type": "android",
            },
        )
        assert claim_resp.status_code == 201
        device_data = claim_resp.json()
        android_token = device_data["token"]
        android_device_id = device_data["device_id"]

        # 3. Authenticate with new Android device token to list devices
        android_headers = {"Authorization": f"Bearer {android_token}"}
        list_resp = client.get("/api/v1/devices", headers=android_headers)
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 1
        assert list_resp.json()["devices"][0]["device_id"] == android_device_id

        # 4. Revoke Android device
        revoke_resp = client.post(
            f"/api/v1/devices/{android_device_id}/revoke",
            headers=dev_headers,
        )
        assert revoke_resp.status_code == 200

        # 5. Android device token is immediately rejected
        rejected_resp = client.get("/api/v1/devices", headers=android_headers)
        assert rejected_resp.status_code == 403
    finally:
        container.memory_repo.close()
