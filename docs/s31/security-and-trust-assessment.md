# Security & Trust-Boundary Assessment (S31.5)

## 1. Executive Summary

NAV's security plane is defined by the **Sx1 Blackbox Security Campaign** (sprints Sx1.1 through Sx1.F). Security enforcement operates as a first-class architectural boundary at the orchestration layer:

- Invocations are intercepted by `core/orchestration/orchestrator.py`.
- Permissions are evaluated by `core/security/policy.py` (`PolicyEngine`).
- System defaults to **fail-closed** behavior.
- **Sx1 is closed and frozen.** No modifications were made to security architecture during S31.

---

## 2. Core Security Architecture

```text
User / Caller Request
        |
        v
  [Orchestrator]
        |
        +---> [SecurityService.authorize(request)]
                    |
                    v
              [PolicyEngine]
              - Pattern match on actor_id, actor_type, capability, action
              - Evaluate PolicyRule (ALLOW / DENY)
                    |
                    +--> DENY  --> Return Response(success=False, error="Authorization denied")
                    |
                    +--> ALLOW --> Proceed to Capability.invoke()
```

### 2.1 Contracts (`core/contracts/security.py`)
- **`ActorType`:** `SYSTEM`, `USER`, `EXTERNAL_AGENT`, `ANONYMOUS`.
- **`ActorIdentity`:** Typed identity carrying `actor_id`, `actor_type`, `trust_level`, and `metadata`.
- **`AuthorizationRequest`:** Encloses actor, capability, action, and context.
- **`AuthorizationDecision`:** Decision (`ALLOW`, `DENY`), reason, and audit metadata.

### 2.2 Default Security Posture
- Default policies require explicit permissions for capability invocation.
- Capabilities like S29 Action enforce an additional internal authorizer callable (`AuthorizerFn`), failing closed on anything other than `SYSTEM_ACTOR`.
- Observation (S30) is categorized as a read/inspection operation and does not require elevated execution authority.

---

## 3. Sx1 Test Verification Footprint

The security plane is protected by **138 dedicated security and attack tests**:

| Test Suite | Purpose | Test Count | Status |
| :--- | :--- | :---: | :--- |
| `test_sx1_1_identity_authority.py` | `ActorIdentity` immutability & authority levels | 11 | PASSED `[VERIFIED]` |
| `test_sx1_2_capability_execution.py` | Capability dispatch sandboxing & permission enforcement | 11 | PASSED `[VERIFIED]` |
| `test_sx1_3_identity_attacks.py` | Impersonation, escalation, and token tampering attacks | 27 | PASSED `[VERIFIED]` |
| `test_sx1_4_context_attacks.py` | Context poisoning and prompt injection vectors | 15 | PASSED `[VERIFIED]` |
| `test_sx1_4_service_boundary.py` | Orchestrator bypass prevention & boundary defense | 24 | PASSED `[VERIFIED]` |
| `test_sx1_f_campaign_ab.py` | Adversarial Campaign A & B validation | 13 | PASSED `[VERIFIED]` |
| `test_sx1_f_campaign_cd.py` | Adversarial Campaign C & D validation | 15 | PASSED `[VERIFIED]` |
| `test_sx1_f_campaign_ef.py` | Adversarial Campaign E & F validation | 10 | PASSED `[VERIFIED]` |
| `test_sx1_f_campaign_gh.py` | Adversarial Campaign G & H validation | 9 | PASSED `[VERIFIED]` |
| `test_sx1_f_campaign_ij.py` | Adversarial Campaign I & J validation | 8 | PASSED `[VERIFIED]` |

All 138 security tests pass cleanly in regression runs.

---

## 4. Observations & Locked Future Scope (Sx2)

### 4.1 Empty `security/` Root Directory
The top-level directory `security/` contains only an empty `.gitkeep` and `__init__.py`. All live security code resides under `core/security/`. This is a cosmetic artifact that creates developer confusion.

### 4.2 Future Concerns Locked Under Sx2
Per `docs/Sx2-Future-Security-Evolution.md`, several advanced concerns remain explicitly locked for future tracks:

- **S2-R01:** Cryptographic Approval Tokens
- **S2-R02:** Cryptographic Persistence Integrity
- **S2-R03:** Distributed / Multi-Device Authority
- **S2-R04:** Multi-Tenant Isolation
- **S2-R05:** Capability Sandboxing (Process / Container isolation)

These areas must remain deferred until explicitly scoped by the project owner.