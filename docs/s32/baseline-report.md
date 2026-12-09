# NAV-S32 — Baseline Verification Report

- **Date**: March 2025
- **Sprint**: NAV-S32 (Foundation Hardening & Quality Gate)
- **Base Commit**: `4ab8d725da87248dcf5f579a682a76f0398b44c2`
- **Annotated Tag**: `v2.8`
- **Working Branch**: `sprint/s32-hardening`
- **Python Version**: 3.13.14
- **pytest**: 9.1.1
- **ruff**: 0.16.6
- **mypy**: 2.3.1 (compiled: yes)

---

## 1. Test Suite Baseline (Pytest)

- **Total Passed**: 1,095
- **Total Skipped**: 2 (`tests/test_voice_live.py::TestVoiceLive::test_press_speak_hear`, `tests/test_persistence_database.py::TestDatabaseConnection::test_live_connection_if_configured` or similar)
- **Total Deselected**: 2
- **Duration**: 23.19s
- **Status**: ALL PASSING (Zero failures).

*Note: S31 reported 1,096 passed and 1 skipped. Verified actual is 1,095 passed and 2 skipped.*

---

## 2. Linter Baseline (Ruff)

Repository-wide scan reported **8 errors across 5 files**:

| File | Line | Rule | Description |
|---|---|---|---|
| `capabilities/action/engine.py` | 20 | UP035 | Import from `collections.abc` instead: `Callable` |
| `capabilities/action/engine.py` | 29 | F401 | `core.contracts.action.is_valid_transition` imported but unused |
| `capabilities/action/service.py` | 8 | I001 | Import block is un-sorted or un-formatted |
| `core/contracts/__init__.py` | 9 | I001 | Import block is un-sorted or un-formatted |
| `core/contracts/action.py` | 24 | F401 | `datetime.timezone` imported but unused |
| `core/contracts/action.py` | 196 | N806 | Variable `_STATE_OUTCOME_MAP` in function should be lowercase |
| `tests/test_s29_action.py` | 7 | I001 | Import block is un-sorted or un-formatted |
| `tests/test_s29_action.py` | 273 | F841 | Local variable `engine` is assigned to but never used |

---

## 3. Type Checking Baseline (Mypy)

Repository-wide scan (`mypy .`) reported **29 errors across 10 files** (238 source files checked).

### 3.1 Production Typing Errors (2 errors in 1 file)
- `capabilities/decision/engine.py:212`: `Item "None" of "AIGateway | None" has no attribute "generate"` `[union-attr]`
- `capabilities/decision/engine.py:315`: `Returning Any from function declared to return "dict[str, Any]"` `[no-any-return]`

### 3.2 Test Typing Errors (27 errors across 9 files)
Discrepancy Note: S31 reported 27 errors attributed to `tests/test_s29_action.py`. Independent verification reveals the 27 errors are distributed as follows:
- `tests/test_sx1_3_identity_attacks.py` (10 errors): Adversarial untyped/object inputs to `ActorIdentity` and immutable collection modifications.
- `tests/test_s29_action.py` (5 errors): Capability action response validation checks where `response.message` or `error` is `str | None`.
- `tests/test_s28_decision.py` (3 errors): In operator checks on `str | None`.
- `tests/test_s28_adversarial.py` (2 errors): In operator checks on `str | None`.
- `tests/test_s30_observation.py` (2 errors): `.lower()` calls on `str | None` attributes.
- `tests/test_s23_external_information.py` (2 errors): `.lower()` call on `str | None` and `no-any-return` on mock method.
- `tests/test_s26_comparison.py` (1 error): In operator check on `str | None`.
- `tests/test_s26_adversarial.py` (1 error): In operator check on `str | None`.
- `tests/test_s29_adversarial.py` (1 error): In operator check on `str | None`.

---

## 4. Discrepancies Against S31 Reconnaissance Report

1. **Ruff File Scope**: S31 reported 8 errors across 4 files. In reality, the 8 errors span 5 files because `core/contracts/__init__.py` has an `I001` sorting issue alongside `capabilities/action/service.py`, `capabilities/action/engine.py`, `core/contracts/action.py`, and `tests/test_s29_action.py`.
2. **Mypy Test Error Distribution**: S31 listed 27 errors as adversarial fixture errors associated with `test_s29_action.py`. In reality, only 5 are in `test_s29_action.py`, 1 in `test_s29_adversarial.py`, 10 in `test_sx1_3_identity_attacks.py`, and the remainder across cognitive capability tests (S23, S26, S28, S30). The patterns are largely `str | None` containment tests in capability responses, and intentional type-boundary attacks in `test_sx1_3`.
3. **Pytest Count**: 1,095 passed / 2 skipped / 2 deselected (vs 1,096 / 1 / 2 reported). Zero test failures.

---

## 5. Phase 0 Conclusion & Approval Readiness

The baseline is verified, completely reproducible, and documented with raw execution logs saved in:
- `docs/s32/baseline-pytest.txt`
- `docs/s32/baseline-ruff.txt`
- `docs/s32/baseline-mypy.txt`

The repository is in a clean starting state on branch `sprint/s32-hardening`. Authorization to proceed with **Phase 1 (Production Typing Hardening)** is ready.
