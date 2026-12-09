# ADR-0028: Privacy-Constrained Adaptive Execution Routing

## Status
Proposed (S-NIM-02)

## Date
2026-12-10

## Context
NAV must execute tasks across local hardware and private server infrastructure without violating user privacy policies or security boundaries.

## Decision
1. Introduce an `ExecutionRouter` and `ExecutionPolicy` interface that evaluates execution targets (`LOCAL_DESKTOP`, `LOCAL_ANDROID`, `PRIVATE_CORE`, `UNAVAILABLE`).
2. Enforce privacy policy as a hard invariant: `LOCAL_ONLY` tasks must never be transmitted over the network under any circumstance.
3. Integrate routing directly with the Sx1 deterministic security plane; authorization occurs prior to target dispatch.
4. When constraints cannot be met, fail honestly with structured limitations instead of silent remote fallbacks.

## Consequences
- User privacy guarantees are strictly enforced at runtime.
- Model capabilities are dynamically selected based on network state and device capacity.
