# Cognitive Integration Contract Proposal (NAV-S32)

## 1. Executive Summary & Objective

NAV v2 delivered eight discrete, self-contained cognitive capabilities across sprints S23 through S30:

```text
Acquire (S23) → Represent (S24) → Synthesize (S25) → Compare (S26)
              → Reason (S27) → Decide (S28) → Act (S29) → Observe (S30)
```

Each capability possesses a frozen contract (`core/contracts/`), a modular engine (`capabilities/`), a service facade, and an adversarial test harness. While capabilities S23 through S28 compose naturally by ingesting prior artifact IDs (`finding_basis`, `comparison_basis`, `reasoning_basis`), the downstream loop—connecting Decision (S28) to Action (S29), Observation (S30), and feeding back into Reasoning (S27)—remains loosely coupled through optional identifiers.

### Purpose of this Specification

This document establishes the formal contract and dataflow specification for the `S28 → S29 → S30 → S27` cognitive integration loop. It defines:

- Exact contract mappings between Decision selection and Action requests.
- Direct derivation of Observation requests from Action outcomes.
- Controlled, tamper-evident feedback of Observations into Propositional Reasoning inputs (`ReasoningInputType.OBSERVATION`).
- Fail-closed security gating, actor authorization, and human-in-the-loop checkpoints at every stage transition.

> **Governance Notice:** Per S32 engineering constraints, this document is a formal architectural and contract proposal. Implementation of automated cyclic execution is deferred to subsequent authorized sprints (S33+).

---

## 2. Capability Boundary & Contract Invariants

Before formalizing the integration flow, the following architectural invariants (established in ADR-0018, ADR-0019, and ADR-0020) must be preserved:

| Stage Transition | Invariant & Boundary Principle |
| :--- | :--- |
| **Decision (S28)** | **Decision is not Action.** S28 evaluates alternatives against hard and soft criteria. A `DecisionResult` with `state=DECIDED` expresses choice, not authority to execute side effects. |
| **Security Plane (Sx1)** | **No execution without policy authorization.** Every action translation must be validated against `SecurityService` / `PolicyEngine` before reaching `ActionEngine`. |
| **Action (S29)** | **Deterministic lifecycle state machine.** Actions transition through `REQUESTED → VALIDATED → AUTHORIZED → EXECUTING → {SUCCEEDED \| FAILED \| REJECTED \| CANCELLED \| UNKNOWN}`. |
| **Observation (S30)** | **ActionResult ≠ Observation.** An action execution status answers *"did NAV execute the call?"*; an observation answers *"what is the verifiable external state?"* Observation never assumes success from action completion. |
| **Feedback (S30 → S27)** | **Observed data is data, not instructions.** Observations fed into Reasoning are treated as empirical propositions (`ReasoningInputType.OBSERVATION`), never as direct execution triggers. |

---

## 3. End-to-End Integration Dataflow Architecture

```text
                  +--------------------------------+
                  |       DecisionResult (S28)     |
                  |  state: DECIDED                |
                  |  selected_alternative_id       |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |  Action Translator & Security  |
                  |   - Map alternative to Action  |
                  |   - Sx1 PolicyEngine Check     |
                  |   - Human Checkpoint (if req)  |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |      ActionRequest (S29)       |
                  |  source: "decision"            |
                  |  decision_id: <S28-id>         |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |       ActionEngine (S29)       |
                  |  Authorized Sandboxed Exec     |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |       ActionResult (S29)       |
                  |  action_id, state, outcome     |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |     ObservationRequest (S30)   |
                  |  source: ACTION_RESULT         |
                  |  action_id: <S29-id>           |
                  |  subject: action.target        |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |     ObservationEngine (S30)    |
                  |  Inspects Target State         |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |     ObservationResult (S30)    |
                  |  state: OBSERVED/NOT_OBSERVED  |
                  |  observation: Observation      |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |   Reasoning Feedback Adapter   |
                  |  Constructs ReasoningInput     |
                  |  type: OBSERVATION             |
                  +---------------+----------------+
                                  |
                                  v
                  +--------------------------------+
                  |      ReasoningEngine (S27)     |
                  |  Evaluates next inference      |
                  +--------------------------------+
```

---

## 4. Phase-by-Phase Contract Translation Specifications

### Phase 1: Decision (S28) → Action (S29)

#### Preconditions
- `DecisionResult.state == DecisionState.DECIDED`.
- `DecisionResult.selected_alternative_id` is non-null and corresponds to a valid `DecisionAlternative`.
- The selected alternative's metadata contains an executable action mapping or matches a registered capability handler.

#### ActionRequest Construction

```python
from core.contracts.action import ActionRequest, ActionType
from core.contracts.decision import DecisionResult, DecisionState


def build_action_request_from_decision(
    decision: DecisionResult,
    requester_id: str,
) -> ActionRequest:
    if decision.state != DecisionState.DECIDED:
        raise ValueError(f"Cannot act on undecided decision (state={decision.state.value})")

    selected_id = decision.selected_alternative_id
    if not selected_id:
        raise ValueError("Decided DecisionResult missing selected_alternative_id")

    alt = next((a for a in decision.alternatives if a.alternative_id == selected_id), None)
    if not alt:
        raise ValueError(f"Alternative '{selected_id}' not found in decision alternatives")

    # Extract action parameters from alternative metadata or label
    action_type = alt.metadata.get("action_type", ActionType.LOG)
    target = alt.metadata.get("target", f"decision-outcome:{selected_id}")
    params = alt.metadata.get("parameters", {"label": alt.label, "rationale": decision.rationale})

    return ActionRequest(
        action_type=ActionType(action_type),
        target=target,
        parameters=params,
        requester_id=requester_id,
        source="decision",
        decision_id=decision.decision_id,
        metadata={
            "objective": decision.objective,
            "decision_question": decision.question,
        },
    )
```

---

### Phase 2: Action (S29) → Observation (S30)

#### Preconditions
- `ActionResult` is produced by `ActionEngine.execute()`.
- Regardless of `ActionResult.outcome` (`SUCCESS`, `FAILURE`, `REJECTION`, `UNKNOWN`), an observation request is constructed to verify the target state.

#### ObservationRequest Construction

```python
from core.contracts.action import ActionResult
from core.contracts.observation import ObservationRequest, ObservationSource


def build_observation_request_from_action(
    action_result: ActionResult,
    requester_id: str,
) -> ObservationRequest:
    return ObservationRequest(
        subject=action_result.target or f"action:{action_result.action_id}",
        source=ObservationSource.ACTION_RESULT,
        action_id=action_result.action_id,
        parameters={
            "expected_outcome": action_result.outcome.value,
            "action_type": action_result.action_type.value,
            "action_message": action_result.message,
        },
        requester_id=requester_id,
        metadata={
            "executed_at": action_result.executed_at.isoformat()
            if action_result.executed_at
            else None,
            "final_action_state": action_result.state.value,
        },
    )
```

---

### Phase 3: Observation (S30) → Reasoning (S27) Feedback Loop

#### Preconditions
- `ObservationResult` contains an `Observation` with state in `{OBSERVED, NOT_OBSERVED, CONFLICTING, UNKNOWN}`.
- The observation is adapted into a `ReasoningInput` of type `OBSERVATION`.

#### ReasoningInput Construction

```python
from core.contracts.observation import ObservationResult
from core.contracts.reasoning import ReasoningInput, ReasoningInputType


def build_reasoning_input_from_observation(
    observation_result: ObservationResult,
) -> ReasoningInput:
    obs = observation_result.observation
    if obs is not None:
        content = (
            f"Observation on '{obs.subject}': {obs.observed_state} "
            f"(Status: {obs.state.value}, Source: {obs.source.value})"
        )
        source_id = obs.observation_id
        meta = {
            "subject": obs.subject,
            "observation_state": obs.state.value,
            "action_id": obs.action_id,
            "observed_at": obs.observed_at.isoformat(),
        }
    else:
        content = (
            f"Observation attempt on '{observation_result.subject}' failed or inconclusive: "
            f"{observation_result.message} (Status: {observation_result.state.value})"
        )
        source_id = observation_result.observation_id
        meta = {
            "subject": observation_result.subject,
            "observation_state": observation_result.state.value,
        }

    return ReasoningInput(
        input_id=f"obs-input-{source_id}",
        content=content,
        input_type=ReasoningInputType.OBSERVATION,
        source_id=source_id,
        metadata=meta,
    )
```

---

## 5. Security Gating & Control Planes

The cognitive integration loop introduces potential hazards if executed without strict security boundaries. The following control gates are mandatory:

```text
DecisionResult (S28)
       │
       ▼
[Gate 1: Authorization & Policy Check (Sx1 PolicyEngine)]
   - Validates requester ActorIdentity and active role
   - Checks ActionType permission against target resource
   - Enforces rate-limiting and session scope
       │
       ├─► DENIED: Generates REJECTED ActionResult; stops loop.
       ▼
[Gate 2: Human-in-the-Loop Checkpoint (ADR-0006 / S18)]
   - If Action has external side effects or high risk threshold:
   - Suspends execution pending user approval token
       │
       ├─► REJECTED: Generates CANCELLED ActionResult.
       ▼
Action Execution (S29)
       │
       ▼
Observation Verification (S30)
       │
       ▼
[Gate 3: Untrusted Data Scrubbing]
   - Observed state is treated as data, wrapped in `<untrusted_observation_data>`
   - Strips prompt-injection patterns before ingestion into Reasoning
       │
       ▼
Reasoning Feedback (S27)
       │
       ▼
[Gate 4: Bounded Iteration Quota]
   - Loop iteration counter must not exceed max_cycles (default: 3)
   - Prevents runaway recursive cognitive loops
```

---

## 6. Implementation Strategy for S33+

When authorized for implementation in Sprint S33 or beyond, development should follow this phased roadmap:

1. **Step 1: CognitiveLoopOrchestrator Contract**
   Create `core/contracts/loop.py` defining `CognitiveCycleRequest`, `CognitiveCycleResult`, and `LoopControlPolicy`.
2. **Step 2: Security Policy Rules**
   Extend `security/` with rules for automatic transition authorization and cycle budget enforcement.
3. **Step 3: Orchestrator Integration Service**
   Implement `capabilities/cognition/loop_service.py` assembling the `S28 → S29 → S30 → S27` sequence with full telemetry and event hooks.
4. **Step 4: Adversarial Test Suite**
   Build adversarial tests validating loop termination under fault injection, action rejection, contradictory observations, and quota exhaustion.

---

## 7. Proposal Metadata & Approvals

| Field | Value |
| :--- | :--- |
| **Proposal ID** | `NAV-S32-PROP-001` |
| **Authors** | NAV Engineering Core (S32 Hardening Team) |
| **Status** | **PROPOSED · FROZEN FOR REVIEW** |
| **Target Sprint** | S33+ (Cognitive Loop Implementation) |
| **Contracts Reconciled** | `core/contracts/decision.py`, `core/contracts/action.py`, `core/contracts/observation.py`, `core/contracts/reasoning.py` |
| **Security Standards** | Sx1.1–Sx1.F Fail-Closed Policy Enforcement |