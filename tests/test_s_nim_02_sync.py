"""Test suite for Outbox Delta Sync & Conflict Resolution (Epic 5, ADR-0029)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from api.app import create_app
from core.contracts.device import DeviceType
from core.contracts.memory import MemoryQuery
from core.contracts.sync import (
    EntityType,
    OperationStatus,
    OutboxOperation,
    SyncBatchRequest,
    SyncOperationType,
)
from core.sync.sqlite_sync_repo import SQLiteSyncRepository
from runtime.application_container import ApplicationContainer


def test_edge_outbox_queue_lifecycle(tmp_path: Path) -> None:
    """Verify local outbox enqueueing, FIFO retrieval, and acknowledgment purging."""
    db_file = tmp_path / "edge_sync.db"
    repo = SQLiteSyncRepository(db_path=db_file)
    now = datetime.now(timezone.utc)

    op1 = OutboxOperation(
        operation_id="op_edge_001",
        device_id="dev_laptop",
        entity_type=EntityType.TURN,
        entity_id="turn_local_1",
        operation_type=SyncOperationType.APPEND_TURN,
        payload={
            "session_id": "sess_1",
            "role": "user",
            "content": "Offline note 1",
            "created_at": now.isoformat(),
        },
        created_at=now,
    )
    op2 = OutboxOperation(
        operation_id="op_edge_002",
        device_id="dev_laptop",
        entity_type=EntityType.TURN,
        entity_id="turn_local_2",
        operation_type=SyncOperationType.APPEND_TURN,
        payload={
            "session_id": "sess_1",
            "role": "assistant",
            "content": "Offline reply 1",
            "created_at": now.isoformat(),
        },
        created_at=now,
    )

    repo.enqueue_outbox_operation(op1)
    repo.enqueue_outbox_operation(op2)

    pending = repo.get_pending_outbox_operations(limit=10)
    assert len(pending) == 2
    assert pending[0].operation_id == "op_edge_001"
    assert pending[1].operation_id == "op_edge_002"

    # Purge acknowledged op1
    repo.mark_outbox_acknowledged(["op_edge_001"])
    remaining = repo.get_pending_outbox_operations(limit=10)
    assert len(remaining) == 1
    assert remaining[0].operation_id == "op_edge_002"


def test_sync_reconcile_batch_idempotency_and_domains(tmp_path: Path) -> None:
    """Verify core sync service applies turns, sessions, memories, and deduplicates."""
    mem_db = tmp_path / "test_mem.db"
    ctx_db = tmp_path / "test_ctx.db"
    dev_db = tmp_path / "test_dev.db"
    led_db = tmp_path / "test_led.db"
    syn_db = tmp_path / "test_syn.db"

    container = ApplicationContainer(
        db_path=mem_db,
        context_db_path=ctx_db,
        device_db_path=dev_db,
        ledger_db_path=led_db,
        sync_db_path=syn_db,
        init_ai=False,
    )

    # 1. Register and pair device
    challenge = container.device_service.create_pairing_challenge("user_sync_test")
    device_rec, token = container.device_service.claim_pairing_challenge(
        challenge_code=challenge.challenge_code,
        device_name="Desktop Workstation",
        device_type=DeviceType.DESKTOP,
    )
    principal = container.device_service.authenticate_token(token)
    assert principal is not None

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    # Create batch with session, turn, memory, and context mutations
    ops = [
        OutboxOperation(
            operation_id="op_sess_01",
            device_id=device_rec.device_id,
            entity_type=EntityType.SESSION,
            entity_id="sess_sync_01",
            operation_type=SyncOperationType.UPSERT_SESSION,
            payload={
                "title": "Synced Session",
                "status": "active",
                "created_at": now_iso,
                "last_activity_at": now_iso,
            },
            created_at=now,
        ),
        OutboxOperation(
            operation_id="op_turn_01",
            device_id=device_rec.device_id,
            entity_type=EntityType.TURN,
            entity_id="turn_sync_01",
            operation_type=SyncOperationType.APPEND_TURN,
            payload={
                "session_id": "sess_sync_01",
                "role": "user",
                "content": "Offline prompt",
                "created_at": now_iso,
            },
            created_at=now,
        ),
        OutboxOperation(
            operation_id="op_mem_01",
            device_id=device_rec.device_id,
            entity_type=EntityType.MEMORY,
            entity_id="mem_sync_key",
            operation_type=SyncOperationType.UPSERT_MEMORY,
            payload={"value": "Edge device secret token", "tags": ["offline", "sync"]},
            created_at=now,
        ),
        OutboxOperation(
            operation_id="op_ctx_01",
            device_id=device_rec.device_id,
            entity_type=EntityType.CONTEXT_FOCUS,
            entity_id="focus_sync_01",
            operation_type=SyncOperationType.SET_FOCUS,
            payload={"topic": "Quantum Guidance", "activity": "Orbital sync testing"},
            created_at=now,
        ),
    ]

    batch = SyncBatchRequest(
        device_id=device_rec.device_id,
        operations=ops,
    )

    # First reconciliation: all operations applied
    pkg1 = container.sync_service.reconcile_batch(batch, principal)
    assert len(pkg1.acknowledged_ids) == 4
    for res in pkg1.results:
        assert res.status == OperationStatus.APPLIED

    # Verify state across stores
    sess_fetched = container.ledger_repo.get_session("sess_sync_01")
    assert sess_fetched is not None
    assert sess_fetched.title == "Synced Session"

    turns = container.ledger_repo.get_turns("sess_sync_01")
    assert len(turns) == 1
    assert turns[0].content == "Offline prompt"
    assert turns[0].device_id == device_rec.device_id

    memories = container.memory_service.retrieve(
        MemoryQuery(query_text="Edge device secret token")
    )
    assert len(memories) >= 1
    assert "Edge device secret token" in memories[0].value

    ctx = container.context_store.get_personal("user_sync_test")
    assert ctx.current_focus is not None
    assert ctx.current_focus.topic == "Quantum Guidance"

    # Second reconciliation with same batch: all marked DUPLICATE without side effects
    pkg2 = container.sync_service.reconcile_batch(batch, principal)
    assert len(pkg2.acknowledged_ids) == 4
    for res in pkg2.results:
        assert res.status == OperationStatus.DUPLICATE


def test_server_delta_distribution_between_devices(tmp_path: Path) -> None:
    """Verify mutations synced by Device A fan-out as inbound deltas to Device B."""
    container = ApplicationContainer(
        db_path=tmp_path / "m.db",
        context_db_path=tmp_path / "c.db",
        device_db_path=tmp_path / "d.db",
        ledger_db_path=tmp_path / "l.db",
        sync_db_path=tmp_path / "s.db",
        init_ai=False,
    )

    # Register Device A (Desktop) and Device B (Android)
    ch_a = container.device_service.create_pairing_challenge("user_shared")
    dev_a, tok_a = container.device_service.claim_pairing_challenge(
        challenge_code=ch_a.challenge_code,
        device_name="Desktop A",
        device_type=DeviceType.DESKTOP,
    )
    princ_a = container.device_service.authenticate_token(tok_a)
    assert princ_a is not None

    ch_b = container.device_service.create_pairing_challenge("user_shared")
    dev_b, tok_b = container.device_service.claim_pairing_challenge(
        challenge_code=ch_b.challenge_code,
        device_name="Android B",
        device_type=DeviceType.ANDROID,
    )
    princ_b = container.device_service.authenticate_token(tok_b)
    assert princ_b is not None

    # Device A syncs a mutation
    now = datetime.now(timezone.utc)
    batch_a = SyncBatchRequest(
        device_id=dev_a.device_id,
        operations=[
            OutboxOperation(
                operation_id="op_delta_01",
                device_id=dev_a.device_id,
                entity_type=EntityType.TURN,
                entity_id="turn_delta_01",
                operation_type=SyncOperationType.APPEND_TURN,
                payload={
                    "session_id": "sess_shared",
                    "role": "user",
                    "content": "Device A update",
                    "created_at": now.isoformat(),
                },
                created_at=now,
            )
        ],
    )
    container.sync_service.reconcile_batch(batch_a, princ_a)

    # Device B requests deltas; should receive Device A's change
    batch_b = SyncBatchRequest(device_id=dev_b.device_id, operations=[])
    pkg_b = container.sync_service.reconcile_batch(batch_b, princ_b)
    assert len(pkg_b.inbound_deltas) == 1
    delta = pkg_b.inbound_deltas[0]
    assert delta.entity_type == EntityType.TURN
    assert delta.entity_id == "turn_delta_01"
    assert delta.origin_device_id == dev_a.device_id
    assert delta.payload["content"] == "Device A update"

    # Device A requesting deltas should NOT receive its own change
    req_a = SyncBatchRequest(device_id=dev_a.device_id, operations=[])
    pkg_a2 = container.sync_service.reconcile_batch(req_a, princ_a)
    assert len(pkg_a2.inbound_deltas) == 0


def test_sync_api_revocation_lockout(tmp_path: Path) -> None:
    """Verify that a revoked device is rejected by the sync HTTP endpoint."""
    container = ApplicationContainer(
        db_path=tmp_path / "m2.db",
        context_db_path=tmp_path / "c2.db",
        device_db_path=tmp_path / "d2.db",
        ledger_db_path=tmp_path / "l2.db",
        sync_db_path=tmp_path / "s2.db",
        init_ai=False,
    )
    app = create_app(container=container)
    client = TestClient(app)

    # Register device
    ch = container.device_service.create_pairing_challenge("user_lockout")
    dev, token = container.device_service.claim_pairing_challenge(
        challenge_code=ch.challenge_code,
        device_name="Lost Device",
        device_type=DeviceType.ANDROID,
    )
    auth_headers = {"Authorization": f"Bearer {token}"}
    req_payload = {
        "device_id": dev.device_id,
        "operations": [],
    }

    # 1. Sync succeeds when device is active
    resp_ok = client.post("/api/v1/sync/batch", json=req_payload, headers=auth_headers)
    assert resp_ok.status_code == 200

    # 2. Administrator revokes device
    container.device_service.revoke_device(dev.device_id)

    # 3. Subsequent sync fails immediately (403 Forbidden)
    resp_revoked = client.post("/api/v1/sync/batch", json=req_payload, headers=auth_headers)
    assert resp_revoked.status_code == 403
