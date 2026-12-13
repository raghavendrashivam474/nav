# ADR-0032: Personal Context, Project Continuity and Memory Intelligence Integration

## Status
Accepted

## Date
2026-12-13

## Context
NAV has established independent subsystems for persistent conversation logging (S-NIM-02 / ADR-0027), multi-device synchronization (S-NIM-03 / ADR-0029), autonomous research and evidence synthesis (S-NIM-04 / ADR-0031), and semantic memory intelligence (S13/S14).

However, in conversational runtime:
1. Ongoing projects (e.g. *"Aryntra OS"*) stored in `SQLiteContextStore` were not automatically linked with architectural decisions, open questions, or research findings in `MemoryService`.
2. Memory commands only supported naive `remember` and `forget`, without support for decision supersession/updates or project tagging through conversational turns.
3. Context composition had no explicit budget limits or research evidence referencing mechanism.

## Decision
1. **Extend `MemoryContextIntegrator`** to support project continuity recognition, project-scoped memory retrieval, research evidence reference inclusion, and hard context character budgeting.
2. **Extend `MemoryService` and `CognitionCapability`** to handle explicit memory updates and supersession (*"Update decision X to Y"*, *"We're no longer using X..."*) while preserving provenance and back-links.
3. **Preserve strict storage boundaries:**
   - Conversation ledger (`nav_ledger.db`): Historical record only.
   - Memory store (`nav_memory.db`): Durable, explicitly managed memories.
   - Context store (`nav_context.db`): Active user/session/project state.
   - Investigation store (`nav_investigations.db`): Source-attributed research evidence.
4. **Enforce bounded prompt composition:** Format structured, labeled context blocks (`[User Personal Context]`, `[Project Continuity]`, `[Relevant Decisions & Memories]`, `[Relevant Research References]`) up to a strict budget ceiling.

## Consequences
### Positive
- NAV achieves continuity across conversations, ongoing projects, and research sessions.
- Users can update or correct outdated decisions without losing historical provenance.
- Context injection remains bounded, lightweight, and auditable.
- No new database engines, vector stores, or external dependencies are introduced.

### Negative
- Natural language update parsing relies on structured regex/patterns until a dedicated semantic intent model is integrated in future sprints.
