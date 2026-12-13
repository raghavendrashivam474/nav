# S-NIM-05 Scenarios & Behavior Verification

## Scenario Matrix

| Scenario | Objective | Storage / Component Involved | Test Case | Status |
|---|---|---|---|---|
| **Scenario A** | Project Continuity (Aryntra OS) | `nav_context.db` (PersonalContext), `nav_memory.db` (Decisions), `MemoryContextIntegrator` | `TestScenarioA_ProjectContinuity` | **PASSED** |
| **Scenario B** | User Preference Retention | `nav_memory.db`, `CognitionCapability`, `MemoryService` | `TestScenarioB_RememberingPreferences` | **PASSED** |
| **Scenario C** | Decision Supersession & Correction | `nav_memory.db`, `CognitionCapability._do_update` | `TestScenarioC_CorrectingMemory` | **PASSED** |
| **Scenario D** | Research Continuity | `NavContext.research`, `MemoryContextIntegrator` | `TestScenarioD_ResearchContinuity` | **PASSED** |
| **Scenario E** | Ambiguous / Missing Reference | `CognitionCapability._do_update`, `_do_forget` | `TestScenarioE_AmbiguousReference` | **PASSED** |
| **Scenario F** | User Control / Explicit Deletion | `nav_memory.db`, `CognitionCapability._do_forget` | `TestScenarioF_UserControlDeletion` | **PASSED** |
| **Context Budget** | Resource-Bounded Prompt Sizing | `ContextualSnapshot.formatted_prompt_block()` | `TestBoundedContextBudgeting` | **PASSED** |

---

## Detailed Scenario Execution

### Scenario A: Aryntra OS Project Continuity
- **Action**: User establishes a project `"Aryntra OS"` with status `"active"` and focus `"Kernel Bootloader"`.
- **Memory Decoupling**: Decisions such as `"Aryntra OS bootloader target is x86_64 UEFI."` are stored in `nav_memory.db` tagged with `project_id="aryntra_os"`.
- **Integration**: Upon encountering prompt hint `"Aryntra OS bootloader"`, `MemoryContextIntegrator` identifies the project, loads active decisions, ranks them by relevance, and formats a project continuity block in `ContextualSnapshot.formatted_prompt_block()`.

### Scenario B: Remembering Preferences with Provenance
- **Action**: User issues `"Remember that I prefer architecture discussions to include tradeoffs and alternatives."`
- **Cognition**: Cognition parses the explicit intent, classifies it as `MemoryType.PREFERENCE`, assigns `Importance.HIGH` and `Confidence.EXPLICIT` with `provenance="explicit_remember"`.
- **Context Injection**: Subsequent context snapshot builds for `"architecture review"` automatically include the preference.

### Scenario C: Decision Correction & Supersession Lifecycle
- **Action**: User states `"We're no longer using VirtualBox. Update that decision to: Primary validation environment is QEMU."`
- **Lifecycle Transition**:
  - Prior record `dec_...` is marked `lifecycle_status="superseded"` and receives metadata pointer `"superseded_by": "dec_new"`.
  - New record `dec_new` is created with `lifecycle_status="active"` and `"supersedes": "dec_old"`.
- **Context Snapshot**: `MemoryContextIntegrator` excludes superseded memories, injecting only the active `QEMU` decision.

### Scenario D: Research Findings Continuity
- **Action**: Research capability records investigation findings in `NavContext.research` (`recent_findings`, `source_ids`).
- **Context Snapshot**: Research references are retrieved non-destructively, surfacing findings and sources under `[Relevant Research References]` without creating artificial memory records.

### Scenario E: Ambiguous References Handled Gracefully
- **Action**: User issues an update to an unknown decision `"Update our non-existent database decision to MySQL."`
- **Response**: NAV informs the user gracefully without crashing or creating orphaned records: `"I couldn't find a matching decision or memory to update."`

### Scenario F: Explicit User Control & Deletion
- **Action**: User requests `"Forget that preference about dark mode."`
- **Memory Service**: Matches the active record, marks it `lifecycle_status="invalidated"` and deletes or excludes it from subsequent context snapshot queries.

### Context Budgeting & Token Ceiling
- **Limit**: Prompt injection is strictly capped at `budget_limit_chars=2500` (~600 tokens). Oversized prompt contexts are cleanly truncated with `...`, preventing context overflow into downstream LLM gateways.
