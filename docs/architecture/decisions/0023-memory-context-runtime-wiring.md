# ADR-0023: Memory and Context Runtime Integration

## Status
Accepted

## Context
`DefaultContextManager` (S12) and `MemoryContextIntegrator` (S14) were implemented and tested, but never connected to `CognitionCapability` or `InteractionLayer`. `CognitionCapability` relied on naive `prompt[:50]` substring lookups, and `ContextStore` was strictly in-memory.

## Decision
1. Wire `MemoryContextIntegrator` into the standard execution pipeline: `InteractionLayer` -> `ContextManager.get_context()` -> `MemoryContextIntegrator.build_snapshot()` -> `CognitionCapability.format_prompt()`.
2. Replace the naive `prompt[:50]` search with multi-dimensional context extraction (active projects, goals, current focus).
3. Back `ContextStore` with SQLite persistence (`data/nav_context.db`) so personal context and active projects survive application restarts.

## Consequences
- **Positive**: Active goals, projects, and ranked memories are seamlessly and intelligently injected into cognitive prompts without manual user intervention.
- **Negative**: Additional SQLite database file to manage and migrate.
