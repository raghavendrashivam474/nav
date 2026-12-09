"""Contracts for privacy-constrained adaptive execution routing (ADR-0028)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ExecutionTarget(str, Enum):
    """Possible physical nodes or clusters for request execution."""

    LOCAL_DESKTOP = "local_desktop"
    LOCAL_ANDROID = "local_android"
    PRIVATE_CORE = "private_core"
    UNAVAILABLE = "unavailable"


class PrivacyLevel(str, Enum):
    """Privacy classification governing network boundary crossing."""

    LOCAL_ONLY = "local_only"
    PRIVATE_CORE_ALLOWED = "private_core_allowed"
    USER_APPROVAL_REQUIRED = "user_approval_required"
    ONLINE_REQUIRED = "online_required"


@dataclass(frozen=True)
class NodeTelemetry:
    """Operational health and capacity snapshot of an execution node."""

    node_id: str
    is_online: bool = True
    cpu_utilization_pct: float = 0.0
    ram_available_mb: int = 4096
    battery_pct: float | None = None
    is_charging: bool | None = None
    is_thermal_throttled: bool = False
    registered_capabilities: tuple[str, ...] = ("cognition", "memory", "research")
    has_local_model: bool = False


@dataclass(frozen=True)
class ExecutionRequest:
    """Invocation context evaluated by the adaptive execution router."""

    request_id: str
    capability: str
    action: str = "invoke"
    privacy_level: PrivacyLevel = PrivacyLevel.PRIVATE_CORE_ALLOWED
    origin_node_id: str = "node_desktop"
    origin_is_mobile: bool = False
    payload: dict[str, Any] = field(default_factory=dict)
    requires_streaming: bool = False
    preferred_target: ExecutionTarget | None = None


@dataclass(frozen=True)
class StructuredLimitation:
    """Explicit, honest limitation description when execution cannot proceed."""

    code: str
    message: str
    remediation: str | None = None
    violated_constraint: str | None = None


@dataclass(frozen=True)
class ExecutionDecision:
    """Deterministic routing decision produced by AdaptiveExecutionRouter."""

    target: ExecutionTarget
    target_node_id: str
    reason: str
    allowed: bool
    limitation: StructuredLimitation | None = None
    evaluation_steps: tuple[str, ...] = ()
