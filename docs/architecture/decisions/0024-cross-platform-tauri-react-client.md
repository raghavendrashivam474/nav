# ADR-0024: Cross-Platform Tauri v2 + React Presentation Layer

## Status
Accepted

## Context
NAV requires a manifestation surface capable of running on Windows, macOS, Linux, and mobile devices with a low memory footprint, system tray presence, and global summoning shortcuts.

## Decision
1. Adopt **Tauri v2** with **React**, **TypeScript**, and **Tailwind CSS** for client manifestation.
2. The UI client contains **zero cognitive or business logic**; it is purely an event-driven I/O surface rendering `PresenceFrame`, chat streams, and audio.
3. The frontend codebase is packaged identically as a desktop binary (via Tauri) and as a standalone Progressive Web App (PWA) for browser/mobile access.

## Consequences
- **Positive**: Tiny binary footprint (~15MB vs ~180MB for Electron); ultra-low idle RAM (~50MB); single shared UI codebase.
- **Negative**: Requires Rust toolchain for building native desktop installers.
