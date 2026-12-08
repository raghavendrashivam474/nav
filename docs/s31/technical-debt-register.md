# Technical Debt Register (S31.6 / S31.7)

This register logs verified defects, architectural gaps, and hygiene issues discovered during Sprint S31. Speculative concerns are excluded.

---

## Debt Summary Matrix

| ID | Category | Component | Severity | Immediate / Deferrable |
|---|---|---|---|---|
| **TD-001** | Implementation Defect | `capabilities/decision/engine.py` | **Medium** | Immediate |
| **TD-002** | Code Hygiene (Ruff) | `capabilities/action/`, `core/contracts/action.py` | **Low** | Immediate |
| **TD-003** | Documentation Defect | `docs/architecture/decisions/` (Duplicate ADR-0006) | **Low** | Immediate |
| **TD-004** | Broken References | `README.md` (`core/ai/`, `docs/sx1/`, `<!-- VERIFY -->`) | **Low** | Immediate |
| **TD-005** | Legal / Metadata | `LICENSE` (Truncated Apache-2.0 notice) | **Medium** | Immediate |
| **TD-006** | Packaging Drift | `pyproject.toml` (Version `0.1.0`, Python 3.12 target) | **Low** | Immediate |
| **TD-007** | Major Doc Drift | `docs/architecture.md`, `docs/roadmap.md`, `CHANGELOG.md` | **Medium** | Immediate (S31) |
| **TD-008** | Untracked Artifact | `.demo_s7_memory.db` (Root stray database) | **Low** | Immediate |
| **TD-009** | Skeleton Dirs | `security/`, `scripts/` (Empty folders) | **Low** | Deferrable |
| **TD-010** | Test Fixture Typing | Mypy union-attr/index errors across 9 test files | **Low** | Deferrable |

---

## Detailed Debt Entries

### TD-001: Decision Engine Null Gateway Handling & Type Incompatibility
- **Affected Component:** `capabilities/decision/engine.py` (Lines 212, 315)
- **Evidence:** Mypy reports `Item "None" of "AIGateway | None" has no attribute "generate"` and `Returning Any from function declared to return "dict[str, Any]"`.
- **Severity:** Medium
- **Impact:** Potential runtime `AttributeError` if `DecisionEngine` is invoked with an uninitialized or `None` AI gateway.
- **Suggested Resolution:** Add explicit null-check and fail-safe raise before calling `gateway.generate()`, and add explicit type annotation to helper return dict.

### TD-002: Residual Ruff Lint Violations in Action Capability
- **Affected Component:** `capabilities/action/engine.py`, `capabilities/action/service.py`, `core/contracts/action.py`, `tests/test_s29_action.py`
- **Evidence:** 8 errors reported by `ruff check .` (`UP035`, `F401`, `I001`, `N806`, `F841`).
- **Severity:** Low
- **Impact:** Linter check failure during automated CI runs.
- **Suggested Resolution:** Run `ruff check --fix` and lowercase local `_STATE_OUTCOME_MAP` in `core/contracts/action.py`.

### TD-003: Duplicate ADR Numbering (ADR-0006 Collision)
- **Affected Component:** `docs/architecture/decisions/`
- **Evidence:** Two distinct files share number `0006`: `0006-personal-context-model.md` and `0006-s18-human-control.md`.
- **Severity:** Low
- **Impact:** Confusion in architectural decision tracking.
- **Suggested Resolution:** Renumber `0006-s18-human-control.md` to `0006b-s18-human-control.md` or sequence appropriately with an explanatory note.

### TD-004: Broken Path References & Verification Placeholders in README
- **Affected Component:** `README.md`
- **Evidence:** References `core/ai/` (actual path is `ai/`) and `docs/sx1/` (actual path is `docs/sx1.1/` .. `docs/sx1.f/`), plus 10 unresolved `<!-- VERIFY -->` comments.
- **Severity:** Low
- **Impact:** Misleading onboarding documentation for developers.
- **Suggested Resolution:** Update paths to point to actual locations and remove verification comment tags.

### TD-005: LICENSE Text Incompleteness
- **Affected Component:** `LICENSE`
- **Evidence:** File is 483 bytes (14 lines), stating "Licensed under the Apache License, Version 2.0" and linking to apache.org, rather than including the full legal text (~11 KB).
- **Severity:** Medium
- **Impact:** Standard repository distribution ambiguity.
- **Suggested Resolution:** Append the full standard Apache 2.0 license text to `LICENSE`.

### TD-006: Packaging Configuration Drift in `pyproject.toml`
- **Affected Component:** `pyproject.toml`
- **Evidence:** Declares `version = "0.1.0"` and `[tool.mypy] python_version = "3.12"`, whereas active tags are `v2.7` and active virtual environment is Python `3.13.14`.
- **Severity:** Low
- **Impact:** Version metadata inaccuracy.
- **Suggested Resolution:** Update package version to `2.7.0` (or `2.7.1`) and align mypy target version.

### TD-007: Severe Root Documentation Drift
- **Affected Component:** `docs/architecture.md`, `docs/roadmap.md`, `docs/development.md`, `CHANGELOG.md`
- **Evidence:** `docs/architecture.md` reflects v0.9; `roadmap.md` and `CHANGELOG.md` are frozen at S6; `development.md` reflects S8.
- **Severity:** Medium
- **Impact:** Severe disorientation for engineers relying on root docs instead of sprint reports.
- **Suggested Resolution:** Update top-level architecture and development docs to reference v2.7 state and point to S31 assessment.

### TD-008: Stray Root SQLite Database Artifact
- **Affected Component:** `.demo_s7_memory.db`
- **Evidence:** 12 KB file present in project root.
- **Severity:** Low
- **Impact:** Cluttered root directory; risks accidental tracking.
- **Suggested Resolution:** Delete file and add `*.db` and `.*.db` to `.gitignore`.

### TD-009: Empty Skeleton Directories
- **Affected Component:** `security/`, `scripts/`
- **Evidence:** Top-level `security/` has only `.gitkeep` and `__init__.py` (all live security code is in `core/security/`); `scripts/` is completely empty.
- **Severity:** Low
- **Impact:** Cosmetic directory noise.
- **Suggested Resolution:** Retain if reserved for future CLI toolchains, or clean up if redundant.

### TD-010: Mypy Noise in Adversarial Test Fixtures
- **Affected Component:** `tests/test_sx1_3_identity_attacks.py`, `tests/test_s28_decision.py`, etc. (27 type errors).
- **Evidence:** Tests intentionally pass malformed types to assert fail-closed behavior, triggering mypy `[arg-type]` and `[union-attr]` warnings.
- **Severity:** Low
- **Impact:** Mypy passes with 29 errors instead of 0.
- **Suggested Resolution:** Add `# type: ignore` comments to intentional attack vectors in test fixtures.
