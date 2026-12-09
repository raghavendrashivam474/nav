# Architectural Decisions & Rationales (NAV-S32)

## 1. Executive Summary

Sprint NAV-S32 operated under strict non-regression and contract-preservation invariants. No breaking modifications were made to frozen capability contracts (S23–S30) or security plane interfaces (Sx1). This document records the key architectural and design decisions adopted during S32 hardening.

---

## 2. Decision Log

### ADR-S32-01: Explicit Model Gateway Defensive Checks in Decision Engine
- **Context:** The Decision Engine (`capabilities/decision/engine.py`) evaluates alternatives using model-assisted reasoning when qualitative criteria cannot be resolved deterministically. If the AI Gateway is unconfigured or returns a null/empty response, an unhandled exception or unparsed string could compromise system availability.
- **Decision:**
  1. Guard against unconfigured gateway (`self._gateway is None`) and empty completions (`response is None or not getattr(response, "content", "").strip()`) by immediately returning `self._fallback_undecided(decision_input, reason)`.
  2. Guard against non-dictionary JSON payloads in `_clean_and_parse_json` by checking `isinstance(parsed, dict)`.
- **Consequences:** Eliminates potential runtime crashes during AI Gateway service degradation; preserves fail-safe epistemological status (`DecisionState.INCONCLUSIVE`).

---

### ADR-S32-02: Module-Level State Outcome Map in Action Contract
- **Context:** Ruff rule `RUF067` flagged mutable dictionary initialization inside `core/contracts/action.py`.
- **Decision:** Promoted `_STATE_OUTCOME_MAP` to a module-level constant rather than re-instantiating it inside class or method scopes.
- **Consequences:** Improves contract load efficiency, avoids mutable class-body anti-patterns, and satisfies Ruff without changing public contract behavior.

---

### ADR-S32-03: Strict Type Assertion Narrowing in Test Suites
- **Context:** 27 Mypy static typing errors existed in test files due to optional attributes (e.g. `resp.error`) and dynamic test fixtures.
- **Decision:**
  1. Add explicit assertion narrowing (`assert resp.error is not None`, `assert item.source.source_url is not None`, `assert isinstance(...)`) before accessing optional attributes.
  2. Add explicit `dict[str, Any]` typing annotations for tampered actor payload dictionaries in adversarial tests.
  3. Strictly prohibit `# type: ignore` comments or test skips.
- **Consequences:** Strengthens test suite assertions; guarantees 0 Mypy errors across all 238 source files while preserving 100% of adversarial coverage.

---

### ADR-S32-04: Cognitive Integration Contract Proposal as Specification-First Deliverable
- **Context:** Connecting Decision (S28), Action (S29), Observation (S30), and Reasoning (S27) into an autonomous loop is a major milestone for NAV. S32's mandate was hardening and stabilization, prohibiting premature implementation of cyclic loops.
- **Decision:** Formally specify the integration contracts and dataflow mappings in `docs/s32/cognitive-integration-contract-proposal.md` with explicit security gating rules, deferring loop execution code to S33+.
- **Consequences:** Establishes clear architectural consensus and contract alignment without destabilizing the current frozen v2.8 baseline.
