"""Integration tests for Cross-Device Conversation Continuity (S-NIM-03 Epic 3).

Verifies authoritative SQLite ledger consistency across Desktop and Android nodes:
- Scenario A: Desktop creates session & messages -> Android retrieves full session & turns.
- Scenario B: Android posts turns -> Desktop retrieves turns with accurate device metadata.
- Scenario C: Offline turn batching -> SyncService idempotently commits and acknowledges operations.
- Scenario D: Device revocation isolation -> Revoked device receives HTTP 403, active devices continue.
- Scenario E: Interleaved turns from multiple paired devices preserve causal ordering and device tags.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.dependencies import get_container
from runtime.application_container import ApplicationContainer


@pytest.fixture
def test_container(tmp_path: Path) -> Generator[ApplicationContainer, None, None]:
    container = ApplicationContainer(
        db_path=tmp_path / "mem.db",
        context_db_path=tmp_path / "ctx.db",
        device_db_path=tmp_path / "dev.db",
        init_ai=False,
    )
    yield container


@pytest.fixture
def client(test_container: ApplicationContainer) -> Generator[TestClient, None, None]:
    app = create_app(container=test_container)
    app.dependency_overrides[get_container] = lambda: test_container
    with TestClient(app) as test_client:
        yield test_client


def test_scenario_a_desktop_to_android_continuity(client: TestClient) -> None:
    """Desktop creates session and submits message; Android node queries and observes full history."""
    dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # 1. Desktop pairing
    challenge_resp = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    )
    assert challenge_resp.status_code == 201
    desktop_code = challenge_resp.json()["challenge_code"]

    desktop_claim = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": desktop_code,
            "device_name": "Workstation-Desktop",
            "device_type": "desktop",
        },
    )
    assert desktop_claim.status_code == 201
    desktop_token = desktop_claim.json()["token"]
    desktop_id = desktop_claim.json()["device_id"]

    # 2. Android pairing
    challenge_resp2 = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    )
    android_code = challenge_resp2.json()["challenge_code"]

    android_claim = client.post(
        "/api/v1/devices/pairing/claim",
        json={
            "challenge_code": android_code,
            "device_name": "Pixel-Phone",
            "device_type": "android",
        },
    )
    assert android_claim.status_code == 201
    android_token = android_claim.json()["token"]
    android_id = android_claim.json()["device_id"]

    # 3. Desktop creates session and sends message turn
    sess_resp = client.post(
        "/api/v1/sessions",
        headers={"Authorization": f"Bearer {desktop_token}"},
    )
    assert sess_resp.status_code == 201
    session_id = sess_resp.json()["session_id"]

    msg_resp = client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Hello from Desktop node", "stream": False},
        headers={"Authorization": f"Bearer {desktop_token}"},
    )
    assert msg_resp.status_code == 200
    assert msg_resp.json()["role"] == "assistant"
    assert msg_resp.json()["device_id"] == "nav_core"

    # 4. Android queries the session and verifies messages with device metadata
    android_sess_resp = client.get(
        f"/api/v1/sessions/{session_id}",
        headers={"Authorization": f"Bearer {android_token}"},
    )
    assert android_sess_resp.status_code == 200
    assert android_sess_resp.json()["session_id"] == session_id

    android_msgs_resp = client.get(
        f"/api/v1/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {android_token}"},
    )
    assert android_msgs_resp.status_code == 200
    turns = android_msgs_resp.json()["messages"]
    assert len(turns) >= 2
    assert turns[0]["role"] == "user"
    assert turns[0]["content"] == "Hello from Desktop node"
    assert turns[0]["device_id"] == desktop_id
    assert turns[1]["role"] == "assistant"
    assert turns[1]["device_id"] == "nav_core"


def test_scenario_b_android_to_desktop_continuity(client: TestClient) -> None:
    """Android submits a turn; Desktop retrieves the session with turns tagged by Android device_id."""
    dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # 1. Pair Android and Desktop
    code1 = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    android_data = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code1, "device_name": "Galaxy-Tab", "device_type": "android"},
    ).json()

    code2 = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    desktop_data = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code2, "device_name": "Laptop", "device_type": "desktop"},
    ).json()

    # 2. Android creates session and sends turn
    sess_id = client.post(
        "/api/v1/sessions",
        headers={"Authorization": f"Bearer {android_data['token']}"},
    ).json()["session_id"]

    client.post(
        f"/api/v1/sessions/{sess_id}/messages",
        json={"text": "Message sent on mobile while walking", "stream": False},
        headers={"Authorization": f"Bearer {android_data['token']}"},
    )

    # 3. Desktop queries messages
    desktop_view = client.get(
        f"/api/v1/sessions/{sess_id}/messages",
        headers={"Authorization": f"Bearer {desktop_data['token']}"},
    ).json()["messages"]

    assert len(desktop_view) >= 2
    assert desktop_view[0]["content"] == "Message sent on mobile while walking"
    assert desktop_view[0]["device_id"] == android_data["device_id"]


def test_scenario_c_offline_outbox_reconciliation_and_idempotency(client: TestClient) -> None:
    """Offline turns queued in outbox are reconciled via POST /api/v1/sync/batch and are idempotent on retry."""
    dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # 1. Pair Android node
    code = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    android = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code, "device_name": "Field-Phone", "device_type": "android"},
    ).json()

    # Create session on Core
    sess_id = client.post(
        "/api/v1/sessions",
        headers={"Authorization": f"Bearer {android['token']}"},
    ).json()["session_id"]

    op1_id = f"op_{uuid.uuid4().hex[:12]}"
    turn1_id = f"turn_{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()

    batch_payload = {
        "device_id": android["device_id"],
        "operations": [
            {
                "operation_id": op1_id,
                "device_id": android["device_id"],
                "entity_type": "turn",
                "entity_id": turn1_id,
                "operation_type": "append_turn",
                "payload": {
                    "session_id": sess_id,
                    "turn_id": turn1_id,
                    "role": "user",
                    "content": "Offline note taken on Android",
                    "device_id": android["device_id"],
                    "created_at": now_iso,
                },
                "created_at": now_iso,
                "base_revision": 1,
            }
        ],
    }

    # 2. Post sync batch
    sync_resp = client.post(
        "/api/v1/sync/batch",
        json=batch_payload,
        headers={"Authorization": f"Bearer {android['token']}"},
    )
    assert sync_resp.status_code == 200
    data = sync_resp.json()
    assert op1_id in data["acknowledged_ids"]
    assert data["results"][0]["status"] == "applied"

    # 3. Verify turn is in the authoritative ledger
    turns = client.get(
        f"/api/v1/sessions/{sess_id}/messages",
        headers={"Authorization": f"Bearer {android['token']}"},
    ).json()["messages"]
    assert any(t["content"] == "Offline note taken on Android" for t in turns)

    # 4. Idempotent re-submission of the same batch produces acknowledged result without duplicate ledger turns
    retry_resp = client.post(
        "/api/v1/sync/batch",
        json=batch_payload,
        headers={"Authorization": f"Bearer {android['token']}"},
    )
    assert retry_resp.status_code == 200
    assert op1_id in retry_resp.json()["acknowledged_ids"]

    turns_after = client.get(
        f"/api/v1/sessions/{sess_id}/messages",
        headers={"Authorization": f"Bearer {android['token']}"},
    ).json()["messages"]
    matching = [t for t in turns_after if t["content"] == "Offline note taken on Android"]
    assert len(matching) == 1


def test_scenario_d_revocation_isolation(client: TestClient) -> None:
    """Revoked device is blocked with 403, while other active devices operate normally."""
    dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # 1. Pair Device A (Desktop) and Device B (Android)
    code_a = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    dev_a = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code_a, "device_name": "Work-PC", "device_type": "desktop"},
    ).json()

    code_b = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    dev_b = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code_b, "device_name": "Lost-Phone", "device_type": "android"},
    ).json()

    # 2. Both create sessions initially
    s_a = client.post("/api/v1/sessions", headers={"Authorization": f"Bearer {dev_a['token']}"})
    assert s_a.status_code == 201

    s_b = client.post("/api/v1/sessions", headers={"Authorization": f"Bearer {dev_b['token']}"})
    assert s_b.status_code == 201

    # 3. Work-PC revokes Lost-Phone
    revoke_resp = client.post(
        f"/api/v1/devices/{dev_b['device_id']}/revoke",
        headers={"Authorization": f"Bearer {dev_a['token']}"},
    )
    assert revoke_resp.status_code == 200

    # 4. Lost-Phone is immediately denied access (HTTP 403)
    denied_msg = client.post(
        f"/api/v1/sessions/{s_b.json()['session_id']}/messages",
        json={"text": "Should fail", "stream": False},
        headers={"Authorization": f"Bearer {dev_b['token']}"},
    )
    assert denied_msg.status_code == 403

    denied_sync = client.post(
        "/api/v1/sync/batch",
        json={"device_id": dev_b["device_id"], "operations": []},
        headers={"Authorization": f"Bearer {dev_b['token']}"},
    )
    assert denied_sync.status_code == 403

    # 5. Work-PC continues to function unhindered
    ok_msg = client.post(
        f"/api/v1/sessions/{s_a.json()['session_id']}/messages",
        json={"text": "Still active and working", "stream": False},
        headers={"Authorization": f"Bearer {dev_a['token']}"},
    )
    assert ok_msg.status_code == 200


def test_scenario_e_interleaved_multi_device_conversation(client: TestClient) -> None:
    """Interleaved turns from Desktop and Android maintain causal order and distinct device provenance."""
    dev_headers = {"Authorization": "Bearer nav-dev-secret-token"}

    # 1. Pair Desktop and Android
    code_d = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    desktop = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code_d, "device_name": "Desktop-Work", "device_type": "desktop"},
    ).json()

    code_m = client.post(
        "/api/v1/devices/pairing/challenge",
        json={"expiry_seconds": 300},
        headers=dev_headers,
    ).json()["challenge_code"]
    mobile = client.post(
        "/api/v1/devices/pairing/claim",
        json={"challenge_code": code_m, "device_name": "Mobile-Device", "device_type": "android"},
    ).json()

    # 2. Desktop starts session
    session_id = client.post(
        "/api/v1/sessions",
        headers={"Authorization": f"Bearer {desktop['token']}"},
    ).json()["session_id"]

    # Desktop sends Turn 1
    client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Turn 1: Started on Desktop", "stream": False},
        headers={"Authorization": f"Bearer {desktop['token']}"},
    )

    # Mobile sends Turn 2
    client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Turn 2: Followed up from Mobile", "stream": False},
        headers={"Authorization": f"Bearer {mobile['token']}"},
    )

    # Desktop sends Turn 3
    client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={"text": "Turn 3: Concluded back on Desktop", "stream": False},
        headers={"Authorization": f"Bearer {desktop['token']}"},
    )

    # 3. Retrieve messages from both sides and verify matching ordering
    desktop_view = client.get(
        f"/api/v1/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {desktop['token']}"},
    ).json()["messages"]

    mobile_view = client.get(
        f"/api/v1/sessions/{session_id}/messages",
        headers={"Authorization": f"Bearer {mobile['token']}"},
    ).json()["messages"]

    assert len(desktop_view) == 6  # 3 user turns + 3 assistant responses
    assert len(mobile_view) == 6

    # Verify user turns have correct device provenance
    user_turns_d = [m for m in desktop_view if m["role"] == "user"]
    assert user_turns_d[0]["content"] == "Turn 1: Started on Desktop"
    assert user_turns_d[0]["device_id"] == desktop["device_id"]

    assert user_turns_d[1]["content"] == "Turn 2: Followed up from Mobile"
    assert user_turns_d[1]["device_id"] == mobile["device_id"]

    assert user_turns_d[2]["content"] == "Turn 3: Concluded back on Desktop"
    assert user_turns_d[2]["device_id"] == desktop["device_id"]
