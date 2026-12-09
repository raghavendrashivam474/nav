"""Privacy-constrained adaptive execution router (Epic 4, ADR-0028)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from core.contracts.execution import (
    ExecutionDecision,
    ExecutionRequest,
    ExecutionTarget,
    NodeTelemetry,
    PrivacyLevel,
    StructuredLimitation,
)

if TYPE_CHECKING:
    from core.security.service import SecurityService

logger = logging.getLogger("NAV.AdaptiveRouter")


class AdaptiveExecutionRouter:
    """Evaluates execution targets in strict sequential order:
    1. Security Authorization (Sx1)
    2. Privacy Policy Invariants
    3. Capability Availability
    4. Connectivity State
    5. Resource & Thermal Capacity
    6. Model Fit & Quality
    7. Latency & Energy Efficiency
    """

    def __init__(
        self,
        security_service: SecurityService | None = None,
        core_node_id: str = "nav_core",
    ) -> None:
        self._security_service = security_service
        self._core_node_id = core_node_id
        self._telemetry_cache: dict[str, NodeTelemetry] = {}

    def update_node_telemetry(self, telemetry: NodeTelemetry) -> None:
        """Register or update telemetry for an active node."""
        self._telemetry_cache[telemetry.node_id] = telemetry

    def get_node_telemetry(self, node_id: str) -> NodeTelemetry | None:
        """Retrieve cached telemetry for a given node."""
        return self._telemetry_cache.get(node_id)

    def route(self, request: ExecutionRequest) -> ExecutionDecision:
        """Compute authoritative execution target for an inbound request."""
        eval_steps: list[str] = []

        # Step 1: Security Authorization Check (Sx1)
        eval_steps.append("1_security_authorization")
        if self._security_service is not None:
            from core.contracts.security import ActorIdentity, ActorType, AuthorizationOutcome

            actor_data = request.payload.get("_actor")
            if isinstance(actor_data, ActorIdentity):
                actor = actor_data
            else:
                actor = ActorIdentity(
                    actor_id=str(request.payload.get("user_id", "anonymous")),
                    actor_type=ActorType.USER,
                    trust_level=0,
                )

            action = f"{request.capability}.{request.action}"
            sec_decision = self._security_service.authorize(
                actor=actor,
                action=action,
                resource=str(request.payload.get("resource", "")),
            )
            if sec_decision.outcome == AuthorizationOutcome.DENY:
                return ExecutionDecision(
                    target=ExecutionTarget.UNAVAILABLE,
                    target_node_id="",
                    reason=f"Security authorization denied: {sec_decision.reason}",
                    allowed=False,
                    limitation=StructuredLimitation(
                        code="ERR_SECURITY_DENIED",
                        message=f"Request denied by Sx1 security policy: {sec_decision.reason}",
                        remediation="Verify actor permissions or capability grants.",
                        violated_constraint="security_policy",
                    ),
                    evaluation_steps=tuple(eval_steps),
                )

            if sec_decision.outcome == AuthorizationOutcome.REQUIRE_APPROVAL:
                is_approved = bool(request.payload.get("_security_approved", False))
                if not is_approved:
                    return ExecutionDecision(
                        target=ExecutionTarget.UNAVAILABLE,
                        target_node_id="",
                        reason=(
                            f"Security authorization requires human approval: {sec_decision.reason}"
                        ),
                        allowed=False,
                        limitation=StructuredLimitation(
                            code="ERR_SECURITY_APPROVAL_REQUIRED",
                            message="Action requires explicit human approval confirmation.",
                            remediation=(
                                "Obtain human confirmation and resubmit with "
                                "_security_approved=True."
                            ),
                            violated_constraint="security_approval",
                        ),
                        evaluation_steps=tuple(eval_steps),
                    )

        # Step 2: Privacy Policy Evaluation
        eval_steps.append("2_privacy_classification")
        origin_telem = self._telemetry_cache.get(
            request.origin_node_id,
            NodeTelemetry(node_id=request.origin_node_id),
        )
        core_telem = self._telemetry_cache.get(
            self._core_node_id,
            NodeTelemetry(node_id=self._core_node_id, is_online=True),
        )

        # Hard Invariant: LOCAL_ONLY must never route off the originating device
        if request.privacy_level == PrivacyLevel.LOCAL_ONLY:
            if not origin_telem.has_local_model and request.capability == "cognition":
                return ExecutionDecision(
                    target=ExecutionTarget.UNAVAILABLE,
                    target_node_id=request.origin_node_id,
                    reason=(
                        "LOCAL_ONLY policy prohibits remote execution, "
                        "but no local model is available."
                    ),
                    allowed=False,
                    limitation=StructuredLimitation(
                        code="ERR_LOCAL_ONLY_UNAVAILABLE",
                        message=(
                            "Request is marked LOCAL_ONLY but local "
                            "execution engine is not provisioned."
                        ),
                        remediation="Install or enable a local model (Ollama/ONNX) on this device.",
                        violated_constraint="privacy_local_only",
                    ),
                    evaluation_steps=tuple(eval_steps),
                )

            target = (
                ExecutionTarget.LOCAL_ANDROID
                if request.origin_is_mobile
                else ExecutionTarget.LOCAL_DESKTOP
            )
            return ExecutionDecision(
                target=target,
                target_node_id=request.origin_node_id,
                reason="Enforced LOCAL_ONLY privacy constraint; executing on originating device.",
                allowed=True,
                evaluation_steps=tuple(eval_steps),
            )

        # Invariant: USER_APPROVAL_REQUIRED
        if request.privacy_level == PrivacyLevel.USER_APPROVAL_REQUIRED:
            is_approved = bool(
                request.payload.get("_user_approved", False)
                or request.payload.get("_security_approved", False)
            )
            if not is_approved:
                return ExecutionDecision(
                    target=ExecutionTarget.UNAVAILABLE,
                    target_node_id=request.origin_node_id,
                    reason="Execution requires user confirmation before network transmission.",
                    allowed=False,
                    limitation=StructuredLimitation(
                        code="ERR_USER_APPROVAL_REQUIRED",
                        message="Transmission of request to Private Core requires user approval.",
                        remediation=(
                            "Prompt user for explicit approval and resubmit with "
                            "_user_approved=True."
                        ),
                        violated_constraint="privacy_user_approval",
                    ),
                    evaluation_steps=tuple(eval_steps),
                )

        # Step 3: Capability Availability
        eval_steps.append("3_capability_availability")
        core_has_capability = request.capability in core_node_id_capabilities(core_telem)
        local_has_capability = request.capability in origin_telem.registered_capabilities or (
            request.capability == "cognition" and origin_telem.has_local_model
        )

        # Step 4: Connectivity State
        eval_steps.append("4_connectivity_state")
        is_core_reachable = core_telem.is_online

        if request.privacy_level == PrivacyLevel.ONLINE_REQUIRED and not is_core_reachable:
            return ExecutionDecision(
                target=ExecutionTarget.UNAVAILABLE,
                target_node_id="",
                reason="ONLINE_REQUIRED constraint failed: Private Core is offline.",
                allowed=False,
                limitation=StructuredLimitation(
                    code="ERR_OFFLINE",
                    message="Network connection to Private Core is currently unavailable.",
                    remediation="Check network connectivity or retry when online.",
                    violated_constraint="connectivity_required",
                ),
                evaluation_steps=tuple(eval_steps),
            )

        # If offline and local model is available, gracefully fallback to local
        if not is_core_reachable:
            if local_has_capability:
                target = (
                    ExecutionTarget.LOCAL_ANDROID
                    if request.origin_is_mobile
                    else ExecutionTarget.LOCAL_DESKTOP
                )
                return ExecutionDecision(
                    target=target,
                    target_node_id=request.origin_node_id,
                    reason="Private Core is offline; executing via local node fallback.",
                    allowed=True,
                    evaluation_steps=tuple(eval_steps),
                )
            return ExecutionDecision(
                target=ExecutionTarget.UNAVAILABLE,
                target_node_id="",
                reason="Private Core is unreachable and local node lacks capability.",
                allowed=False,
                limitation=StructuredLimitation(
                    code="ERR_UNREACHABLE_NO_FALLBACK",
                    message="Core is offline and device cannot execute capability locally.",
                    remediation="Restore network connectivity.",
                    violated_constraint="reachability",
                ),
                evaluation_steps=tuple(eval_steps),
            )

        # Step 5: Resource & Thermal Capacity
        eval_steps.append("5_resource_capacity")
        # On mobile, avoid heavy compute if battery is low (<15%) and discharging
        if request.origin_is_mobile and origin_telem.battery_pct is not None:
            if origin_telem.battery_pct < 15.0 and not (origin_telem.is_charging or False):
                if core_has_capability:
                    return ExecutionDecision(
                        target=ExecutionTarget.PRIVATE_CORE,
                        target_node_id=self._core_node_id,
                        reason="Mobile battery critical (<15%); offloading compute to core.",
                        allowed=True,
                        evaluation_steps=tuple(eval_steps),
                    )

        # If origin is thermally throttled, offload to core if allowed
        if origin_telem.is_thermal_throttled and core_has_capability:
            return ExecutionDecision(
                target=ExecutionTarget.PRIVATE_CORE,
                target_node_id=self._core_node_id,
                reason="Origin device is thermally throttled; offloading to Private Core.",
                allowed=True,
                evaluation_steps=tuple(eval_steps),
            )

        # Step 6 & 7: Model Fit, Latency, and Preferred Target
        eval_steps.append("6_model_fit_and_latency")
        if request.preferred_target == ExecutionTarget.LOCAL_DESKTOP and local_has_capability:
            return ExecutionDecision(
                target=ExecutionTarget.LOCAL_DESKTOP,
                target_node_id=request.origin_node_id,
                reason="Satisfied explicit caller preference for local desktop execution.",
                allowed=True,
                evaluation_steps=tuple(eval_steps),
            )

        # Standard default: When core is reachable and capable, dispatch to Private Core
        if core_has_capability:
            return ExecutionDecision(
                target=ExecutionTarget.PRIVATE_CORE,
                target_node_id=self._core_node_id,
                reason="Routing to Private NAV Core for authoritative execution.",
                allowed=True,
                evaluation_steps=tuple(eval_steps),
            )

        # If core doesn't have capability but local does
        if local_has_capability:
            target = (
                ExecutionTarget.LOCAL_ANDROID
                if request.origin_is_mobile
                else ExecutionTarget.LOCAL_DESKTOP
            )
            return ExecutionDecision(
                target=target,
                target_node_id=request.origin_node_id,
                reason="Private Core lacks capability; executing locally.",
                allowed=True,
                evaluation_steps=tuple(eval_steps),
            )

        return ExecutionDecision(
            target=ExecutionTarget.UNAVAILABLE,
            target_node_id="",
            reason="No registered node possesses the requested capability.",
            allowed=False,
            limitation=StructuredLimitation(
                code="ERR_CAPABILITY_NOT_FOUND",
                message=f"Capability '{request.capability}' is unavailable on all nodes.",
                remediation="Ensure capability is enabled on Private Core or local device.",
                violated_constraint="capability_presence",
            ),
            evaluation_steps=tuple(eval_steps),
        )


def core_node_id_capabilities(core_telem: NodeTelemetry) -> tuple[str, ...]:
    """Helper to extract registered capabilities for Private Core."""
    return core_telem.registered_capabilities
