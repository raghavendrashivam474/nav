# NAV Repository Baseline & Environment Foundation (S31.1)

## 1. Git State & History
- **Repository Path:** `C:\Users\ragha\Documents\Anti-grav\NAV`
- **Active Branch:** `main` [VERIFIED]
- **Working Tree Cleanliness:** Clean (0 uncommitted modifications) [VERIFIED]
- **Latest Commit:** `bbba1e3` (`docs: capture future NAV vision`, 2026-09-29) [VERIFIED]
- **Latest Implementation Tag:** `v2.7` (Commit `0a642ca`, `docs(s30): document observation architecture and ADR-0020`) [VERIFIED]
- **Post-v2.7 History:**
  - `bbba1e3` — Added `docs/vision/future-vision.md` (Additive vision document).
  - `f70adfe` — Updated `README.md`, added `LICENSE`, modified `pyproject.toml` (+1 dependency line).
  - Both commits are documentation/metadata updates; implementation remains frozen at v2.7.

### Release Tag Trail
The repository preserves a clear linear history interleaved with security campaigns:
- `v0.1` – `v0.2` (S1–S2 Foundation)
- `v1.6` – `v1.12` (Historical iterative milestones)
- `v2.0` – `v2.2` (S23 External Information, S24 Evidence, S25 Synthesis)
- `vx1.1` – `vx1.f` (Sx1 Security Hardening Campaign A–J)
- `v2.3` – `v2.7` (S26 Comparison, S27 Reasoning, S28 Decision, S29 Action, S30 Observation)

---

## 2. Runtime & Toolchain Baseline
Executed independently using Python virtual environment located at `.venv`:
- **Python Runtime:** Python `3.13.14` (Windows x64) [VERIFIED]
- **Test Runner:** `pytest 9.1.1` [VERIFIED]
- **Linter & Formatter:** `ruff 0.16.6` [VERIFIED]
- **Static Type Checker:** `mypy 2.3.1` (compiled) [VERIFIED]

### Toolchain Configuration Gaps
- `pyproject.toml` specifies `requires-python = ">=3.10"`.
- `pyproject.toml` configures `[tool.mypy] python_version = "3.12"`, whereas the active virtual environment executes under Python `3.13.14`.
- `pyproject.toml` lists package version as `0.1.0` despite git tags reaching `v2.7`.

---

## 3. Package & Dependency Management
Declared in `pyproject.toml`:
### Core Dependencies
- `httpx >= 0.27.0` (HTTP client for external acquisition and web search)
- `ddgs >= 9.0.0` (DuckDuckGo search provider)
- `pypdf >= 4.0.0` (PDF extraction in research retrieval)

### Optional Dependencies
- `dev`: `ruff >= 0.4.0`, `mypy >= 1.10.0`, `pytest >= 8.0.0`
- `voice`: `sounddevice >= 0.4.6`, `numpy >= 1.24`, `faster-whisper >= 1.0.0`, `pyttsx3 >= 2.90`

No undeclared third-party dependencies are required for core execution.

---

## 4. Root & Source Directory Topology

```text
NAV/
├── .venv/ # Local Python 3.13 virtual environment
├── ai/ # AI Gateway, Providers (Ollama, OpenAI), Router
├── capabilities/ # Cognitive, Memory, Research, and Work modules
│ ├── action/ # S29 Action execution engine & capability
│ ├── cognition/ # Historical S3 Cognition capability
│ ├── comparison/ # S26 Comparison engine & capability
│ ├── decision/ # S28 Decision engine & capability
│ ├── evidence/ # S24/S25 Evidence store, synthesizer, relations
│ ├── external_information/ # S23 Information acquisition & provider registry
│ ├── memory/ # SQLite memory repository & semantic service
│ ├── observation/ # S30 Observation engine & capability
│ ├── reasoning/ # S27 Reasoning engine & capability
│ ├── research/ # Historical S7-S10 Research pipeline & investigation repo
│ └── work/ # Historical S17 Work planner, execution & sqlite repo
├── core/ # Orchestration, Unified Contracts, Security & Context
│ ├── capabilities/ # Capability registry
│ ├── context/ # ContextStore & DefaultContextManager
│ ├── contracts/ # 16 Typed, implementation-agnostic contracts
│ ├── environment/ # Device, platform, and runtime identity
│ ├── orchestration/ # Security-enforced request orchestrator
│ └── security/ # PolicyEngine, PolicyRule, SecurityService
├── data/ # Runtime SQLite storage (nav_memory.db)
├── docs/ # Architecture records, guides, vision, and sprint history
├── interfaces/ # Interaction layer, presence renderer, and voice pipeline
├── scripts/ # Empty directory [DEBT]
├── security/ # Empty directory (.gitkeep) [DEBT]
├── tests/ # 74 test files, 1039 test functions
├── .demo_s7_memory.db # Stray root database artifact [DEBT]
├── demo_s6.py - demo_s19.py # Historical standalone demonstrations [DEBT]
├── LICENSE # Abbreviated 14-line Apache 2.0 notice [DEBT]
├── pyproject.toml # Packaging & toolchain config
└── README.md # Front-door documentation
```

---

## 5. Build & Test Entry Points
- Full Test Suite: `.venv\Scripts\python.exe -m pytest -q --tb=short`
- Linter Check: `.venv\Scripts\python.exe -m ruff check .`
- Type Check: `.venv\Scripts\python.exe -m mypy .`
