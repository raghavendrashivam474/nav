# S-NIM-02: Privacy-Constrained Adaptive Execution Routing

## 1. Architectural Invariant (ADR-0028)
User privacy constraints are non-negotiable hard boundaries. A request explicitly classified or marked as `LOCAL_ONLY` must never leave the originating device node under any circumstances—even if local capabilities fail, are degraded, or a remote cloud cluster is available.

## 2. Seven-Step Deterministic Routing Decision Order
When an edge node receives an interaction request, the `AdaptiveExecutionRouter` resolves the execution target in strict priority order:

1. **Explicit Privacy Policy**: If `PrivacyConstraint.LOCAL_ONLY`, target is unconditionally `LOCAL_NODE`.
2. **Device Hardware Capability Profile**: Check if the local node possesses sufficient compute, RAM, or edge LLM runtime.
3. **Core Network Reachability & Health**: Probe Private Core health status and latency.
4. **Latency Sensitivity**: If sub-second voice/interaction response is required and local inference meets threshold, prefer local.
5. **Context Density / Model Tier**: If the query requires high-capacity multi-hop reasoning or extensive memory recall, prefer `PRIVATE_CORE`.
6. **Task Capability Availability**: Direct tools/capabilities to the specific node hosting the physical resource.
7. **Graceful Fallback**: If `PRIVATE_CORE` is unreachable and policy permits `FALLBACK_ALLOWED`, route to `LOCAL_NODE` with degraded notification.

## 3. Sx1 Security Gating
Before dispatching to any provider:
- The request action is evaluated by `SecurityService.evaluate_action()`.
- Untrusted inputs or actions requiring explicit confirmation return `PENDING_APPROVAL` or `DENIED` before any model inference or tool invocation occurs.