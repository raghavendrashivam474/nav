"""Unit and integration test suite for Adaptive Execution Orchestrator (Epic 4, ADR-0028)."""

from __future__ import annotations

from core.contracts.execution import (
    ExecutionRequest,
    ExecutionTarget,
    NodeTelemetry,
    PrivacyLevel,
)
from core.contracts.security import ActorIdentity, ActorType
from core.orchestration.adaptive_router import AdaptiveExecutionRouter
from core.security.service import SecurityService


def test_routing_sx1_security_denial_blocks_dispatch() -> None:
    """Verify Sx1 security policy denial aborts evaluation at Step 1."""
    sec = SecurityService()
    router = AdaptiveExecutionRouter(security_service=sec)

    # In default policy: Agent attempting work.take_over is hard DENIED
    agent_actor = ActorIdentity(
        actor_id="agent_sub",
        actor_type=ActorType.AGENT,
        trust_level=0,
    )
    req = ExecutionRequest(
        request_id="req_sec_01",
        capability="work",
        action="take_over",
        privacy_level=PrivacyLevel.PRIVATE_CORE_ALLOWED,
        payload={"_actor": agent_actor},
    )

    decision = router.route(req)
    assert not decision.allowed
    assert decision.target == ExecutionTarget.UNAVAILABLE
    assert decision.limitation is not None
    assert decision.limitation.code == "ERR_SECURITY_DENIED"
    assert "1_security_authorization" in decision.evaluation_steps


def test_routing_sx1_approval_required_blocks_dispatch() -> None:
    """Verify Sx1 security policy requiring human approval blocks until confirmed."""
    sec = SecurityService()
    router = AdaptiveExecutionRouter(security_service=sec)

    # In default policy: User attempting work.cancel requires human approval
    user_actor = ActorIdentity(
        actor_id="user_admin",
        actor_type=ActorType.USER,
        trust_level=0,
    )
    req_unapproved = ExecutionRequest(
        request_id="req_sec_02",
        capability="work",
        action="cancel",
        privacy_level=PrivacyLevel.PRIVATE_CORE_ALLOWED,
        payload={"_actor": user_actor, "_security_approved": False},
    )

    dec1 = router.route(req_unapproved)
    assert not dec1.allowed
    assert dec1.target == ExecutionTarget.UNAVAILABLE
    assert dec1.limitation is not None
    assert dec1.limitation.code == "ERR_SECURITY_APPROVAL_REQUIRED"

    # Now with human approval confirmed
    req_approved = ExecutionRequest(
        request_id="req_sec_03",
        capability="work",
        action="cancel",
        privacy_level=PrivacyLevel.PRIVATE_CORE_ALLOWED,
        payload={"_actor": user_actor, "_security_approved": True},
    )
    # Core has work capability registered
    router.update_node_telemetry(
        NodeTelemetry(node_id="nav_core", registered_capabilities=("work",))
    )

    dec2 = router.route(req_approved)
    assert dec2.allowed
    assert dec2.target == ExecutionTarget.PRIVATE_CORE


def test_routing_local_only_invariant_never_crosses_network() -> None:
    """Verify LOCAL_ONLY tasks never dispatch to Private Core even when Core is online."""
    router = AdaptiveExecutionRouter()

    # Desktop node with local model provisioned
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="node_desktop_workstation",
            has_local_model=True,
            registered_capabilities=("cognition", "memory"),
        )
    )
    # Core is online and active
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="nav_core",
            is_online=True,
            registered_capabilities=("cognition", "research", "memory"),
        )
    )

    req = ExecutionRequest(
        request_id="req_priv_01",
        capability="cognition",
        privacy_level=PrivacyLevel.LOCAL_ONLY,
        origin_node_id="node_desktop_workstation",
        origin_is_mobile=False,
    )

    decision = router.route(req)
    assert decision.allowed
    assert decision.target == ExecutionTarget.LOCAL_DESKTOP
    assert decision.target_node_id == "node_desktop_workstation"
    assert "Enforced LOCAL_ONLY" in decision.reason


def test_routing_local_only_fails_honestly_when_no_local_engine() -> None:
    """Verify LOCAL_ONLY fails honestly if originating device has no local engine."""
    router = AdaptiveExecutionRouter()

    # Device has NO local model
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="node_thin_client",
            has_local_model=False,
        )
    )
    # Private Core is readily available
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="nav_core",
            is_online=True,
            registered_capabilities=("cognition",),
        )
    )

    req = ExecutionRequest(
        request_id="req_priv_02",
        capability="cognition",
        privacy_level=PrivacyLevel.LOCAL_ONLY,
        origin_node_id="node_thin_client",
    )

    decision = router.route(req)
    # Must NOT route to nav_core despite core availability!
    assert not decision.allowed
    assert decision.target == ExecutionTarget.UNAVAILABLE
    assert decision.limitation is not None
    assert decision.limitation.code == "ERR_LOCAL_ONLY_UNAVAILABLE"


def test_routing_user_approval_required_enforcement() -> None:
    """Verify USER_APPROVAL_REQUIRED blocks transmission until explicit approval is attached."""
    router = AdaptiveExecutionRouter()
    router.update_node_telemetry(NodeTelemetry(node_id="nav_core", is_online=True))

    req_unapproved = ExecutionRequest(
        request_id="req_appr_01",
        capability="cognition",
        privacy_level=PrivacyLevel.USER_APPROVAL_REQUIRED,
        origin_node_id="node_desktop",
        payload={"_user_approved": False},
    )

    dec1 = router.route(req_unapproved)
    assert not dec1.allowed
    assert dec1.limitation is not None
    assert dec1.limitation.code == "ERR_USER_APPROVAL_REQUIRED"

    # With explicit approval confirmed by user
    req_approved = ExecutionRequest(
        request_id="req_appr_02",
        capability="cognition",
        privacy_level=PrivacyLevel.USER_APPROVAL_REQUIRED,
        origin_node_id="node_desktop",
        payload={"_user_approved": True},
    )

    dec2 = router.route(req_approved)
    assert dec2.allowed
    assert dec2.target == ExecutionTarget.PRIVATE_CORE


def test_routing_offline_fallback_and_online_requirement() -> None:
    """Verify offline local fallback and honest failure when connectivity is required."""
    router = AdaptiveExecutionRouter()

    # Core is offline
    router.update_node_telemetry(NodeTelemetry(node_id="nav_core", is_online=False))
    # Desktop has local capabilities
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="node_desktop",
            has_local_model=True,
            registered_capabilities=("cognition",),
        )
    )

    # 1. Standard request falls back to local execution
    req_standard = ExecutionRequest(
        request_id="req_offline_01",
        capability="cognition",
        privacy_level=PrivacyLevel.PRIVATE_CORE_ALLOWED,
        origin_node_id="node_desktop",
    )
    dec_fallback = router.route(req_standard)
    assert dec_fallback.allowed
    assert dec_fallback.target == ExecutionTarget.LOCAL_DESKTOP
    assert "Private Core is offline" in dec_fallback.reason

    # 2. Request marked ONLINE_REQUIRED fails honestly
    req_online_req = ExecutionRequest(
        request_id="req_offline_02",
        capability="research",
        privacy_level=PrivacyLevel.ONLINE_REQUIRED,
        origin_node_id="node_desktop",
    )
    dec_online_err = router.route(req_online_req)
    assert not dec_online_err.allowed
    assert dec_online_err.target == ExecutionTarget.UNAVAILABLE
    assert dec_online_err.limitation is not None
    assert dec_online_err.limitation.code == "ERR_OFFLINE"


def test_routing_mobile_battery_and_thermal_offloading() -> None:
    """Verify mobile offloads to Private Core when battery is critical or device is throttled."""
    router = AdaptiveExecutionRouter()
    router.update_node_telemetry(NodeTelemetry(node_id="nav_core", is_online=True))

    # Phone is at 8% battery and discharging
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="node_pixel_9",
            battery_pct=8.0,
            is_charging=False,
            has_local_model=True,
        )
    )

    req_mobile = ExecutionRequest(
        request_id="req_batt_01",
        capability="cognition",
        privacy_level=PrivacyLevel.PRIVATE_CORE_ALLOWED,
        origin_node_id="node_pixel_9",
        origin_is_mobile=True,
    )

    dec_batt = router.route(req_mobile)
    assert dec_batt.allowed
    assert dec_batt.target == ExecutionTarget.PRIVATE_CORE
    assert "battery critical" in dec_batt.reason

    # Desktop is thermally throttled
    router.update_node_telemetry(
        NodeTelemetry(
            node_id="node_throttled_pc",
            is_thermal_throttled=True,
            has_local_model=True,
        )
    )
    req_thermal = ExecutionRequest(
        request_id="req_therm_01",
        capability="cognition",
        privacy_level=PrivacyLevel.PRIVATE_CORE_ALLOWED,
        origin_node_id="node_throttled_pc",
        origin_is_mobile=False,
    )
    dec_thermal = router.route(req_thermal)
    assert dec_thermal.allowed
    assert dec_thermal.target == ExecutionTarget.PRIVATE_CORE
    assert "thermally throttled" in dec_thermal.reason
